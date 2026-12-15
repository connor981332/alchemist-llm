// Single slot, greedy only. A posting points immediately after a matching trigram.
#include <unordered_map>
struct Spans {
    std::vector<int> history, prev;
    std::unordered_map<uint64_t,int> head;
    uint64_t key(int i) {
        return (uint64_t(history[i-3])<<40) | (uint64_t(history[i-2])<<20) | history[i-1];
    }
    template<class Slot>
    void choose(Slot & s, int mode) {
        int offset = s.stats.n_gen;
        auto start = ggml_time_us();
        if (offset == 1) {
            head.clear(); history.clear(); prev.clear();
            head.reserve(s.spec_prompt.size());
        }
        auto append = [&](int token) {
            int i = history.size();
            prev.push_back(0);
            if (i >= 3) {
                int & last = head[key(i)];
                prev[i] = last;
                last = i;
            }
            history.push_back(token);
        };
        while (history.size() < s.spec_prompt.size()) append(s.spec_prompt[history.size()]);
        append(s.sampled);
        int n = history.size();
        auto indexed = ggml_time_us();
        int best = 0, pos = 0, count = 0;
        auto it = head.find(key(n));
        for (int i = it==head.end()?0:it->second; i && count<64; i=prev[i]) {
            ++count;
            int len=3;
            while (len<i && len<64 && history[i-len-1]==history[n-len-1]) ++len;
            if (len>best) { best=len; pos=i; }
        }
        int width = std::min({7,n-pos,s.get_n_draft_max()});
        if (mode==1 ? best>=3 : mode==4 ? best>=16 && width==7 : best>=6 && width>=4) {
            if (mode==2 && best<10) width=std::min(4,width);
            s.spec_draft.assign(history.begin()+pos,history.begin()+pos+width);
        }
        fprintf(stderr,"SPAN %d %d %d %d %lld %lld %zu %zu\n",offset,best,count,pos,
            (long long)(indexed-start),(long long)(ggml_time_us()-indexed),
            head.size(),head.bucket_count());
    }
};
static Spans spans;
static std::vector<int> truth;
static int policy;
