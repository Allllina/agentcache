#include "../admission/replay.hpp"
#include <random>

void verify_copies(){
    for(auto m:{Copies::newest,Copies::oldest}){
        Published p(4,m);
        int key=0;
        for(int i=1;i<=4;i++)p.publish(i,key);
        assert(key==(m==Copies::newest?4:1));
        p.evict(2,key);
        p.evict(key,key);
        assert(key==3);
        p.evict(3,key);
        p.evict(key,key);
        assert(!key && p.duplicates==3 && p.fallback==2);
    }
}
int main(int argc,char**argv){
    verify_copies();check();
    if(argc==1)return 0;
    cout<<"window,k,visibility,copies,policy,queued,sum_us,delayed,max_extra_us,worst_id,duplicates,fallback,span_us\n";
    for(int a=1;a<argc;++a){
        string file=argv[a];char w=file.at(file.size()-7);
        ifstream input(file),times(string("parallel/")+w+".time");
        auto trace=read_trace(input);assert(trace.size()==5000);
        vector<Job> jobs(5000);vector<int> order;ID keys=0;
        for(int i=0;i<5000;++i){
            size_t n;auto& j=jobs[i];times>>j.start>>j.end>>n;
            assert(times && j.end>=j.start && n==trace[i].size());
            keys=max(keys,trace[i].back());order.push_back(i);
        }
        mt19937 gen(61);
        for(int i=4999;i>0;--i)swap(order[i],order[gen()%(i+1)]);
        stable_sort(order.begin(),order.end(),[&](int x,int y){return jobs[x].start<jobs[y].start;});
        const int target=1036;
        for(int k:{32,16})for(bool early:{false,true})
        for(auto mode:{Copies::legacy,Copies::newest,Copies::oldest}){
            vector<Cost> fifo;
            for(string policy:{"fifo","future","count4","freeze"}){
                if(policy=="freeze" && (w!='L'||k!=32||early))continue;
                Audit audit;
                if(w=='L' && k==32)audit.target=target;
                if(policy=="freeze")audit.freeze_at=jobs[target].start;
                auto r=replay(trace,jobs,order,k*1024,keys,early,policy=="fifo"?0:4,0,0,
                              (policy=="future"||policy=="freeze")?Guard::future:Guard::none,mode,&audit);
                if(policy=="fifo")fifo=r.waits;
                int delayed=0,id=-1; Cost worst=0;
                for(int i:order){
                    Cost diff=r.waits[i]-fifo[i];delayed+=diff>0;
                    if(diff>worst){worst=diff;id=i;}
                }
                string name=mode==Copies::legacy?"legacy":mode==Copies::newest?"newest":"oldest";
                cout<<w<<','<<k<<','<<(early?"early":"late")<<','<<name<<','<<policy<<','
                    <<5000-count(r.waits.begin(),r.waits.end(),0)<<','<<accumulate(r.waits.begin(),r.waits.end(),0LL)
                    <<','<<delayed<<','<<worst<<','<<id<<','<<audit.duplicates<<','<<audit.fallback<<','<<r.span<<endl;
                if(audit.target>=0){
                    for(auto s:audit.heads)if(s.id==target)
                        cerr<<"head,"<<name<<','<<policy<<','<<early<<','<<s.at-jobs[target].start<<','<<s.free<<','<<s.hits<<','<<s.shared<<','<<s.admitted<<','<<audit.unique_keys<<'\n';
                    for(auto h:audit.holders)
                        cerr<<"pin,"<<name<<','<<policy<<','<<early<<','<<h.id<<','<<h.blocks<<','<<h.exclusive<<','<<h.start<<','<<h.end<<'\n';
                }
            }
        }
    }
}
