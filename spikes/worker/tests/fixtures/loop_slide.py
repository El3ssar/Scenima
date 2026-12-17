# A slide whose script never returns, for the worker client's timeout test.
from scenima_spike import Slide, box


class Forever(Slide):
    def objects(self):
        self.panel = box(width=100, height=100, color="#3366ff")

    def layout(self):
        pass

    def script(self):
        while True:
            pass
