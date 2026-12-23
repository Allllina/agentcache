#include "../admission/replay.hpp"
#include <random>

void gate_tests(){
    History h;
    h.active[0]=0;
    assert(!h.permits(0));
    h.past.assign(16,10);
    assert(h.permits(0) && !h.permits(1) && !h.permits(10));
    h.finish(0,11);
    assert(h.past.back()==11 && h.active.empty());
    Trace trace{{1,2},{3,4,5},{6}};
    vector<Job> jobs(3);
    jobs[0].end=5000000;
    jobs[1].start=1; jobs[1].end=2;
    jobs[2].start=2000000; jobs[2].end=3000000;
    auto run=[&](Guard guard){return replay(trace,jobs,{0,1,2},3,6,false,4,0,0,guard);};
    assert(run(Guard::age).waits[2]>0);
    assert(run(Guard::history).waits[2]>0);
    assert(run(Guard::future).waits[2]==0);
    jobs[2].end=6000000;
    assert(run(Guard::future).waits[2]>0);
    assert(run(Guard::none).waits[1]==5999999);
}

int main(int argc,char** argv){
    admission_tests();gate_tests();
    if(argc==1)return 0;
    cout<<"window,k,visibility,policy,queued,sum_us,p95_us,p99_us,max_us,p99_extra_us,worst_extra_us,helped,harmed,span_us,passes\n";
    for(int arg=1;arg<argc;arg++){
        string path=argv[arg];char w=path.at(path.size()-7);
        ifstream in(path),times(string("parallel/")+w+".time");
        auto trace=read_trace(in);
        assert(trace.size()==5000 && times);
        vector<Job> jobs(trace.size());
        vector<int> order;
        ID keys=0;
        for(int i=0;i<5000;i++){
            auto& j=jobs[i];size_t n;
            times>>j.start>>j.end>>n;
            assert(times && j.end>=j.start && trace[i].size()==n);
            keys=max(keys,trace[i].back());
            order.push_back(i);
        }
        mt19937 gen(61);
        for(int i=4999;i>0;--i)swap(order[i],order[gen()%(i+1)]);
        stable_sort(order.begin(),order.end(),[&](int a,int b){return jobs[a].start<jobs[b].start;});
        for(int k:{16,32})for(bool early:{false,true}){
            vector<Cost> fifo;
            for(string policy:{"fifo","count4","quarter","age","history","future"}){
                Guard guard=policy=="age"?Guard::age:policy=="history"?Guard::history:
                    policy=="future"?Guard::future:Guard::none;
                auto result=replay(trace,jobs,order,k*1024,keys,early,policy=="fifo"?0:4,0,policy=="quarter"?4:0,guard);
                auto& v=result.waits;
                if(policy=="fifo")fifo=v;
                vector<Cost> extra;
                int helped=0,harmed=0;
                for(size_t i=0;i<v.size();i++){
                    helped+=v[i]<fifo[i];harmed+=v[i]>fifo[i];
                    extra.push_back(max(Cost(0),v[i]-fifo[i]));
                }
                sort(v.begin(),v.end());sort(extra.begin(),extra.end());
                cout<<w<<','<<k<<','<<(early?"early":"late")<<','<<policy<<','
                    <<v.size()-count(v.begin(),v.end(),0)<<','<<accumulate(v.begin(),v.end(),0LL)
                    <<','<<v[4749]<<','<<v[4949]<<','<<v.back()<<','<<extra[4949]<<','<<extra.back()
                    <<','<<helped<<','<<harmed<<','<<result.span<<','
                    <<accumulate(result.passed.begin(),result.passed.end(),0)<<endl;
            }
        }
    }
}
