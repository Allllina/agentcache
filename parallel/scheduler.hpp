#pragma once
#include "../live/cache.hpp"
#include <queue>
#include "../mechanism/copies.hpp"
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
    Published copies;
    Scheduler(int cap,int keys,bool sc,bool immediate,Copies mode=Copies::legacy):Pool(cap,keys,true,sc),refs(cap+1),available(cap),early(immediate),copies(cap,mode){}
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
            if(q[i].key)copies.evict(i,index[q[i].key]);
            q[i].key=r[j];p.push_back(i);
            if(early)copies.publish(i,index[r[j]]);
        }
        assert(available>=0);
        return true;
    }
    void finish(Job& job){
        for(int j=int(job.slots.size())-1;j>=0;j--){
            int i=job.slots[j];assert(refs[i]>0);
            if(!early && size_t(j)>=job.hits)copies.publish(i,index[q[i].key]);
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
