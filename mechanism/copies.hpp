#pragma once
#include <vector>
#include <cassert>

// Per-slot circular lists in publication order. The external index selects
// either the oldest or the newest published copy. Unpublished slots have no link.
enum class Copies { legacy, newest, oldest };
struct Published {
    Copies mode;
    std::vector<int> next,prev;
    long long duplicates=0, fallback=0;
    Published(int n,Copies m):mode(m),next(n+1),prev(n+1){}
    void publish(int i,int& selected){
        if(selected)++duplicates;
        if(mode==Copies::legacy){selected=i;return;}
        assert(!next[i]);
        if(!selected){next[i]=prev[i]=selected=i;return;}
        int first=mode==Copies::oldest ? selected : next[selected];
        int last=prev[first];
        next[last]=prev[first]=i;prev[i]=last;next[i]=first;
        if(mode==Copies::newest)selected=i;
    }
    void evict(int i,int& selected){
        if(mode==Copies::legacy){if(selected==i)selected=0;return;}
        assert(next[i] && selected);
        if(next[i]==i){assert(selected==i);selected=0;}
        else{
            if(selected==i){
                selected=mode==Copies::oldest?next[i]:prev[i];
                ++fallback;
            }
            next[prev[i]]=next[i];prev[next[i]]=prev[i];
        }
        next[i]=prev[i]=0;
    }
};
