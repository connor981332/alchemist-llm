from pathlib import Path
p=Path('ggml/src/ggml-backend.cpp')
s=p.read_text()
i=s.index("int split_backend_id = split->backend_id;",s.index("static enum ggml_status ggml_backend_sched_compute_splits"))
s=s[:i]+"auto start27 = ggml_time_us();\n        "+s[i:]
marker='enum ggml_status ec = ggml_backend_graph_compute_async(split_backend, &split->graph);'
assert s.count(marker)==1
s=s.replace(marker,'''auto begin27 = ggml_time_us();
            '''+marker+'''
            auto end27 = ggml_time_us();
            if (getenv("TRACE27")) {
                int experts = 0;
                for (int i=0;i<split->graph.n_nodes;++i) {
                    experts += split->graph.nodes[i]->op == GGML_OP_MUL_MAT_ID;
                }
                fprintf(stderr,"MS26 split %s %d %lld %lld\\n",ggml_backend_name(split_backend),
                    experts,(long long)(begin27-start27),(long long)(end27-begin27));
            }''')
p.write_text(s)
