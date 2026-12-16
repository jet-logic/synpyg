from .base import Base
from .layer import Layer
from .grouping import Grouping
from .canvas import Canvas
from .track.track import Track


class RootTrack(Track):
    def __init__(self, root: "Root", **kwargs):
        super().__init__(**kwargs)
        self.root = root


class Root(Grouping):
    # Strategic root parent:
    # - It holds only a Canvas
    # - For parsing, serializing sif
    # - Provides track
    def __init__(self, **canvas_attrs):
        super().__init__()
        self.track = RootTrack(self)
        self.canvas_attrs = canvas_attrs | dict(
            fps=24.0, width=480, height=270, view_box=(-4, 2.25, 4, -2.25)
        )

    def set_canvas(self, k: Canvas):
        self.remove_children()
        self.append_child(k)
        return k

    @property
    def canvas(self):
        for c in self.children():
            if isinstance(c, Canvas):
                return c
        x = Canvas(**self.canvas_attrs)
        self.append_child(x)
        return x

    # track
    def __matmul__(self, offset: float):
        return self.track.sub(offset * 1.0)

    def _insert_layer(self, before: Base | None, layer: Base) -> None:
        return self.canvas._insert_layer(before, layer)

    def find_layer(
        self, index: int | str, kind: type[Layer], default: Layer | None = None
    ) -> Layer:
        return self.canvas.find_layer(index, kind, default)

    def load_sif(self, path: str):
        from .xmlio import load_sif

        self.set_canvas(load_sif(path))
        return self
