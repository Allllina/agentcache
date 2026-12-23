#include "../parallel/scheduler.hpp"
#include <deque>
#include <iomanip>
#include <limits>

struct Result {
    Stats scored, warm;
    vector<Cost> waits;
    vector<int> passed;
    Cost span = 0;
};

Result replay(const Trace& trace, vector<Job> jobs, const vector<int>& order,
              int cap, ID keys, bool early, int limit, int warmup, int divisor = 0) {
    Scheduler pool(cap, keys, false, early);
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
                running.emplace(now + (job.end - job.start), id);
                started = true;
                break;
            }
            largest_skipped = max(largest_skipped, size);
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

int main(int argc,char** argv) {
    tests(); check(); admission_tests();
    if(argc==1) return 0;
    bool adaptive = string(argv[1])=="--adaptive";
    const vector<int> budgets = adaptive ? vector<int>{0,1,4,16} : vector<int>{0,1,4,5000};
    cout<<"window,k,mode,"<<(adaptive?"divisor":"limit")<<",waited,mean_us,p95_us,p99_us,max_us,span_us,max_passed,total,prefix,helped,harmed,worst_extra_us\n";
    cout<<setprecision(15);
    for(int arg=adaptive?2:1;arg<argc;arg++){
        string path=argv[arg];
        char w=path.at(path.size()-7);
        ifstream input(path), times(string("parallel/")+w+".time");
        if(!input || !times) throw runtime_error("missing trace or timing file");
        auto trace=read_trace(input);
        assert(trace.size()==5000);
        vector<Job> jobs(trace.size());
        vector<int> order;
        ID keys=0;
        for(int i=0;i<5000;++i){
            size_t n;
            auto& j=jobs[i];
            times>>j.start>>j.end>>n;
            assert(times && j.end>=j.start && trace[i].size()==n);
            keys=max(keys,trace[i].back());
            order.push_back(i);
        }
        stable_sort(order.begin(),order.end(),[&](int a,int b){return jobs[a].start<jobs[b].start;});
        vector<Cost> fifo;
        for(int k:{16,32,64}) for(bool early:{true,false}) for(int setting:budgets){
            int limit = adaptive && setting ? 4 : setting;
            int divisor = adaptive ? setting : 0;
            auto result=replay(trace,jobs,order,k*1024,keys,early,limit,1000,divisor);
            auto& v=result.waits;
            if(limit==0) fifo=v;
            int helped=0, harmed=0;
            Cost worst=0;
            for(size_t i=0;i<v.size();++i){
                helped+=v[i]<fifo[i];
                harmed+=v[i]>fifo[i];
                worst=max(worst,v[i]-fifo[i]);
            }
            sort(v.begin(),v.end());
            cout<<w<<','<<k<<','<<(early?"early":"late")<<','<<setting<<','
                <<v.size()-count(v.begin(),v.end(),0)<<','<<accumulate(v.begin(),v.end(),0LL)/double(v.size())
                <<','<<v[4749]<<','<<v[4949]<<','<<v.back()<<','<<result.span<<','
                <<*max_element(result.passed.begin(),result.passed.end())<<','
                <<result.scored.total<<','<<result.scored.prefix<<','<<helped<<','<<harmed<<','<<worst<<endl;
        }
    }
}
