from scenima import *


class Broken(Slide):
    title = "Broken"

    def script(self):
        self.start()
        raise RuntimeError("this slide fails on purpose")
