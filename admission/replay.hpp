#pragma once
#include "../parallel/scheduler.hpp"
#include "../gate/history.hpp"
#include <deque>
#include <iomanip>
#include <limits>

enum class Guard { none, age, history, future };
struct Snapshot {
    Cost at;
    int id,free,hits,shared;
    bool admitted;
};
struct Audit {
    vector<Snapshot> heads;
    int target=-1;
    Cost freeze_at=numeric_limits<Cost>::max();
    struct Holder {int id,blocks,exclusive; Cost start,end;};
    vector<Holder> holders;
    int unique_keys=0;
    long long duplicates=0, fallback=0;
};
struct Result {
    Stats scored, warm;
    vector<Cost> waits;
    vector<int> passed;
    Cost span = 0;
};

Result replay(const Trace& trace, vector<Job> jobs, const vector<int>& order,
              int cap, ID keys, bool early, int limit, int warmup, int divisor = 0, Guard guard = Guard::none, Copies mode=Copies::legacy, Audit* audit=nullptr) {
    History history;
    Scheduler pool(cap, keys, false, early, mode);
    Result out;
    out.waits.assign(jobs.size(), -1);
    out.passed.resize(jobs.size());
    using Event = pair<Cost,int>;
    priority_queue<Event, vector<Event>, greater<Event>> running;
    deque<int> ready;
    // Charge the full footprint until a backfill completes, even for shared pins.
    vector<int> charge(jobs.size());
    int outstanding = 0;
    size_t next = 0;
    Cost now = jobs[order.front()].start;
    while (next < jobs.size() || !ready.empty() || !running.empty()) {
        while (!running.empty() && running.top().first <= now) {
            int done = running.top().second;
            outstanding -= charge[done];
            assert(outstanding >= 0);
            if(guard==Guard::history) history.finish(done,now);
            pool.finish(jobs[done]);
            running.pop();
        }
        while (next < jobs.size() && jobs[order[next]].start <= now)
            ready.push_back(order[next++]);

        // A saturated request blocks overtaking from every position behind it.
        bool started = false;
        int largest_skipped = 0;
        for (size_t j = 0; j < min<size_t>(8, ready.size()); ++j) {
            int id = ready[j];
            Job& job = jobs[id];
            int size = int(trace[id].size());
            // Keep space for each skipped request individually after regular jobs drain.
            int budget = divisor ? min(cap / divisor, cap - largest_skipped) : cap;
            bool allowed = !divisor || j == 0 || outstanding + size <= budget;
            if(j && audit && now>=audit->freeze_at) break;
            if(j && guard==Guard::history && !history.permits(now)) break;
            if(j && guard==Guard::future){
                assert(!running.empty());
                allowed = job.end-job.start <= running.top().first-now;
            }
            if(audit && j==0) {
                if(id==audit->target && audit->holders.empty()){
                    vector<ID> pinned;
                    auto live=running;
                    while(!live.empty()){
                        auto [end,other]=live.top();live.pop();
                        int exclusive=0;
                        for(int slot:jobs[other].slots){
                            exclusive+=pool.refs[slot]==1;
                            pinned.push_back(pool.q[slot].key);
                        }
                        audit->holders.push_back({other,int(jobs[other].slots.size()),exclusive,
                            jobs[other].start+out.waits[other]-now,end-now});
                    }
                    sort(pinned.begin(),pinned.end());
                    audit->unique_keys=int(unique(pinned.begin(),pinned.end())-pinned.begin());
                }
                int hits=0,shared=0;
                for(auto key:trace[id]){
                    int slot=pool.index[key];if(!slot)break;
                    ++hits;shared+=pool.refs[slot]>0;
                }
                audit->heads.push_back({now,id,pool.available,hits,shared,size-shared<=pool.available});
            }
            if (allowed && pool.admit(trace[id], job, id < warmup ? out.warm : out.scored)) {
                for (size_t b = 0; b < j; ++b) ++out.passed[ready[b]];
                if (divisor && j > 0) {
                    charge[id] = size;
                    outstanding += size;
                    assert(outstanding <= budget);
                }
                ready.erase(ready.begin() + j);
                assert(out.waits[id] == -1);
                out.waits[id] = now - job.start;
                if(guard==Guard::history) history.active.emplace(id,now);
                running.emplace(now + (job.end - job.start), id);
                started = true;
                break;
            }
            largest_skipped = max(largest_skipped, size);
            if(guard==Guard::age && now-job.start>=1000000) break;
            if (out.passed[id] >= limit) break;
        }
        if (started) continue;
        if (running.empty() && next == jobs.size() && ready.empty()) break;
        if (running.empty() && !ready.empty()) throw runtime_error("request exceeds capacity");
        Cost arrival = next < jobs.size() ? jobs[order[next]].start : numeric_limits<Cost>::max();
        now = running.empty() ? arrival : min(arrival, running.top().first);
    }
    assert(pool.available == cap && outstanding == 0);
    assert(*min_element(out.waits.begin(), out.waits.end()) >= 0);
    assert(*max_element(out.passed.begin(), out.passed.end()) <= limit);
    if(audit){
        audit->duplicates=pool.copies.duplicates;
        audit->fallback=pool.copies.fallback;
    }
    out.span = now - jobs[order.front()].start;
    return out;
}

void admission_tests() {
    Trace r{{1,2},{3,4},{5},{6}};
    vector<Job> jobs(4);
    jobs[0].end=10;
    for(int i=1;i<=3;++i){jobs[i].start=i;jobs[i].end=i+2;}
    auto run=[&](int limit){return replay(r,jobs,{0,1,2,3},3,6,true,limit,0);};
    assert(run(0).waits == vector<Cost>({0,9,8,9}));
    auto one = run(1);
    assert(one.waits == vector<Cost>({0,9,0,7}));
    assert(one.passed[1]==1 && run(4).passed[1]==2);
    // A long backfill can delay the oldest job even under a count cap.
    jobs[2].end=30;
    r[1]={3,4,7};
    auto late = replay(r,jobs,{0,1,2,3},3,7,false,1,0);
    assert(late.waits[1]==29);
    auto reserved = replay(r,jobs,{0,1,2,3},3,7,false,4,0,1);
    assert(reserved.waits[1]==9 && reserved.passed[1]==0);
    r[1]={3,4};
    auto bounded = replay(r,jobs,{0,1,2,3},3,7,false,4,0,1);
    assert(bounded.waits[2]==0 && bounded.waits[1]==9);
    auto tiny = replay(r,jobs,{0,1,2,3},3,7,false,4,0,4);
    assert(tiny.waits==run(0).waits);
}
