#include "scheduler.hpp"
int main(int argc,char** argv){
    tests();check();
    if(argc==1)return 0;
    cout<<"window,k,policy,mode,total,prefix,hole_blocks,waited,peak_jobs,peak_pinned\n";
    for(int arg=1;arg<argc;arg++){
        string path=argv[arg];char w=path[path.size()-7];
        ifstream f(path),times(string("parallel/")+w+".time");
        auto trace=read_trace(f);assert(trace.size()==5000);
        vector<Job> jobs(trace.size());vector<int> order;ID keys=0;
        for(int i=0;i<5000;i++){
            size_t n;auto& j=jobs[i];times>>j.start>>j.end>>n;
            assert(times&&j.end>=j.start&&trace[i].size()==n);
            keys=max(keys,trace[i].back());order.push_back(i);
        }
        for(string mode:{"completion","arrival","early","late"}){
            if(mode=="arrival")stable_sort(order.begin(),order.end(),[&](int x,int y){return jobs[x].start<jobs[y].start;});
            for(int k:{16,32,64})for(bool sc:{false,true}){
                Scheduler s(k*1024,keys,sc,mode!="late");Stats a,warm;
                using Event=pair<Cost,int>;
                priority_queue<Event,vector<Event>,greater<Event>> events;
                int peak=0,busy=0,waited=0;Cost now=0;
                auto release=[&](){s.finish(jobs[events.top().second]);events.pop();};
                for(int i:order){
                    auto& j=jobs[i];now=max(now,j.start);
                    while(!events.empty()&&events.top().first<=now)release();
                    while(!s.admit(trace[i],j,i<1000?warm:a)){
                        assert(!events.empty());now=events.top().first;
                        while(!events.empty()&&events.top().first<=now)release();
                    }
                    busy=max(busy,k*1024-s.available);
                    if(mode=="arrival"||mode=="completion"){s.finish(j);continue;}
                    waited+=now>j.start;
                    events.emplace(now+(j.end-j.start),i);peak=max(peak,int(events.size()));
                }
                while(!events.empty())release();
                assert(s.available==k*1024);
                cout<<w<<","<<k<<","<<(sc?"second_chance":"lru")<<","<<mode<<","<<a.total<<","<<a.prefix<<","<<a.holes<<","<<waited<<","<<peak<<","<<busy<<endl;
            }
        }
    }
}
