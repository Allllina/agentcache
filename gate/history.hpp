#pragma once
#include <algorithm>
#include <deque>
#include <map>
#include <vector>

// Input consists solely of past completions and currently observable start times.
struct History {
    std::deque<Cost> past;
    std::map<int,Cost> active;
    void finish(int id, Cost now) {
        past.push_back(now-active.at(id));
        if(past.size()>128) past.pop_front();
        active.erase(id);
    }
    bool permits(Cost now) const {
        if(past.size()<16 || active.empty()) return false;
        std::vector<Cost> sample(past.begin(),past.end());
        std::sort(sample.begin(),sample.end());
        Cost forecast=sample[(9*sample.size()-1)/10];
        for(auto [id,start]:active){
            Cost elapsed=now-start;
            auto first=std::upper_bound(sample.begin(),sample.end(),elapsed);
            auto survivors=sample.end()-first;
            if(survivors<4 || first[(survivors-1)/4]-elapsed<forecast)
                return false;
        }
        return true;
    }
};
