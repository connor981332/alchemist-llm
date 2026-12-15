"""Single experimental switch. Change only the routed mat-vec threshold."""
from pathlib import Path
p=Path('ggml/src/ggml-vulkan/ggml-vulkan.cpp')
src=p.read_text()
key='return ids->ne[1] <= 8 &&'
assert src.count(key)==1
p.write_text(src.replace(key,'''static const int limit = getenv("MS_WIDE") ? 17 : 8;
    return ids->ne[1] <= limit &&'''))
