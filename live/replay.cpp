// Serial block replay. Input: one JSON array of unsigned block IDs per request.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <unordered_map>
using namespace std;
using ID=uint32_t;
using Cost=int64_t;
using Trace=vector<vector<ID>>;
Cost cost(Cost n){return n*(864+n);}

Trace read_trace(istream& f){
    Trace trace;
    unordered_map<uint64_t,ID> trie;
    string s;
    while(getline(f,s)){
        auto i=s.find('['), end=s.find(']');
        assert(i<end && end<s.size());
        vector<ID> seq;
        ID parent=0;
        while(++i<end){
            if(s[i]==' '||s[i]==',')continue;
            assert(isdigit(s[i]));
            uint64_t x=0;
            do {x=x*10+s[i]-'0';assert(x<=UINT32_MAX);} while(++i<end && isdigit(s[i]));
            assert(i==end||s[i]==','||s[i]==' ');
            uint64_t key=(uint64_t(parent)<<32)|x;
            parent=trie.emplace(key,trie.size()+1).first->second;
            seq.push_back(parent);
        }
        assert(!seq.empty());
        trace.push_back(std::move(seq));
    }
    return trace;
}
struct Slot{ID key=0;int prev=0,next=0;bool ref=false;};
struct Stats{Cost all=0,prefix=0,total=0,holes=0,duplicates=0;};
struct Pool{
    vector<Slot> q;
    vector<int> index;
    bool reverse,second;
    Pool(int cap,int keys,bool rev,bool sc):q(cap+1),index(keys+1),reverse(rev),second(sc){
        for(int i=1;i<=cap;i++)push(i);
    }
    void pop(int i){
        auto &s=q[i]; q[s.prev].next=s.next;q[s.next].prev=s.prev;
    }
    void push(int i){
        int tail=q[0].prev;
        q[i].prev=tail;q[i].next=0;q[tail].next=i;q[0].prev=i;
    }
    void run(const vector<ID>& r,bool sparse,Stats& a){
        assert(r.size()<q.size());
        vector<int> pinned(r.size());
        bool continuous=true;
        a.total+=cost(r.size());
        for(size_t j=0;j<r.size();++j){
            int i=index[r[j]];
            if(!i){continuous=false;continue;}
            a.all+=865+2*j;
            if(continuous)a.prefix+=865+2*j;else a.holes++;
            if(continuous||sparse){
                pop(i);pinned[j]=i;q[i].ref=second;
            }
        }
        for(size_t j=0;j<r.size();++j){
            if(pinned[j])continue;
            int i=q[0].next;assert(i);
            while(q[i].ref){
                q[i].ref=false;pop(i);push(i);i=q[0].next;
            }
            pop(i);
            if(q[i].key && index[q[i].key]==i)index[q[i].key]=0;
            if(index[r[j]])a.duplicates++;
            q[i].key=r[j];index[r[j]]=i;pinned[j]=i;
        }
        if(reverse)std::reverse(pinned.begin(),pinned.end());
        for(int i:pinned)push(i);
    }
};
void tests(){
    Pool p(3,5,true,false);Stats s;
    p.run({1,2,3},false,s);p.run({4},false,s);
    assert(!p.index[3]&&p.index[1]&&p.index[2]);
    Pool f(3,5,false,false);Stats t;
    f.run({1,2,3},false,t);f.run({4},false,t);
    assert(!f.index[1]&&f.index[2]);
    Pool copy=f;
    f.run({1,2},false,t);assert(t.all==867&&t.prefix==0&&t.holes==1);
    Stats u;copy.run({1,2},true,u);assert(copy.index[1]!=f.index[1]&&copy.index[2]!=f.index[2]);
    Pool dup(5,6,false,false);Stats d;
    dup.run({2},false,d);dup.run({1,2},false,d);
    assert(d.duplicates==1);
    Pool pin(2,3,true,true);Stats a;
    pin.run({1,2},false,a);pin.run({1,3},false,a);
    assert(pin.index[1]&&pin.index[3]&&!pin.index[2]&&a.prefix==865);
}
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
