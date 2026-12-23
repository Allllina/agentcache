#define main serial_main
#include "../live/replay.cpp"
#undef main
#include <queue>
#include <numeric>
struct Job{
    Cost start,end;
    vector<int> slots;
    size_t hits=0;
};
struct Scheduler:Pool {
    vector<int> refs;
    int available;
    bool early;
    Scheduler(int cap,int keys,bool sc,bool immediate):Pool(cap,keys,true,sc),refs(cap+1),available(cap),early(immediate){}
    bool admit(const vector<ID>& r, Job& job, Stats& a){
        size_t h=0,shared=0;
        for(auto key:r){
            int i=index[key];if(!i)break;
            h++;shared+=refs[i]>0;
        }
        if(r.size()-shared>size_t(available))return false;
        a.total+=cost(r.size());a.prefix+=cost(h);
        for(size_t j=h;j<r.size();j++)a.holes+=index[r[j]]!=0;
        job.hits=h;
        auto& p=job.slots;
        p.reserve(r.size());
        for(size_t j=0;j<h;j++){
            int i=index[r[j]];
            if(refs[i]++==0){pop(i);available--;}
            q[i].ref=second;p.push_back(i);
        }
        for(size_t j=h;j<r.size();j++){
            int i=q[0].next;assert(i);
            while(q[i].ref){
                q[i].ref=false;pop(i);push(i);i=q[0].next;
            }
            assert(!refs[i]);pop(i);refs[i]=1;available--;
            if(q[i].key&&index[q[i].key]==i)index[q[i].key]=0;
            q[i].key=r[j];p.push_back(i);
            if(early)index[r[j]]=i;
        }
        assert(available>=0);
        return true;
    }
    void finish(Job& job){
        for(int j=int(job.slots.size())-1;j>=0;j--){
            int i=job.slots[j];assert(refs[i]>0);
            if(!early && size_t(j)>=job.hits)index[q[i].key]=i;
            if(--refs[i]==0){push(i);available++;}
        }
        job.slots.clear();
    }
};
void check(){
    for(bool early:{true,false}){
        Scheduler s(3,5,false,early);Stats a;Job x{},y{},z{};
        bool ok=s.admit({1,2},x,a);assert(ok);
        ok=s.admit({1,3},y,a);assert(ok==early);
        assert(!s.admit({4,5},z,a));
        s.finish(x);
        if(early){assert(s.refs[s.index[1]]==1);s.finish(y);}
        else{assert(s.index[1]);assert(s.admit({1,3},y,a));s.finish(y);}
        assert(s.available==3&&a.prefix==865);
    }
}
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
