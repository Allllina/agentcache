#include "replay.hpp"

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
