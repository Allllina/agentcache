#include "cache.hpp"
int main(int argc,char**argv){
    tests();if(argc==1)return 0;
    cout<<"window,k,release,policy,lookup,all_saved,prefix_saved,total,hole_blocks,duplicate_writes\n";
    for(int arg=1;arg<argc;arg++){
        string path=argv[arg];ifstream f(path);auto trace=read_trace(f);
        assert(trace.size()==5000);ID keys=0;
        for(auto&r:trace)keys=max(keys,r.back());
        for(int k:{16,32,64})for(bool rev:{true,false})for(bool sc:{false,true})for(bool sparse:{true,false}){
            Pool pool(k*1024,keys,rev,sc);Stats a,warm;
            for(int i=0;i<5000;i++)pool.run(trace[i],sparse,i<1000?warm:a);
            cout<<path[path.size()-7]<<","<<k<<","<<(rev?"reverse":"forward")<<","<<(sc?"second_chance":"lru")<<","<<(sparse?"all":"prefix")<<","<<a.all<<","<<a.prefix<<","<<a.total<<","<<a.holes<<","<<a.duplicates<<endl;
        }
    }
    return 0;
}
