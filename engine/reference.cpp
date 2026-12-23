#include "../parallel/scheduler.hpp"

// One line per serial request, with exact hit count derived from pinned slots.
int main(int argc,char** argv) {
    if (argc!=2) return 2;
    int cap=stoi(argv[1]);
    Trace trace=read_trace(cin);
    ID keys=0;
    for(const auto& r:trace) keys=max(keys,r.back());
    Scheduler pool(cap,keys,false,true);
    Stats stats;
    for(const auto& r:trace){
        Job job{};
        if(!pool.admit(r,job,stats)) return 3;
        cout<<job.hits<<'\n';
        pool.finish(job);
    }
}
