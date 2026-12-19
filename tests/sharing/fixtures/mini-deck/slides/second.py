from scenima import *
from scenima import asset
from lib.labels import label


class Second(Slide):
    title = "Second"

    def objects(self):
        rows = len(asset("data/rows.csv").read_text().split()) - 1
        self.a = label(f"{rows} rows")
        self.b = label("Done")

    def layout(self):
        look(self.a, size=64, at=(960, 480), anchor="center")
        look(self.b, size=48, at=(960, 640), anchor="center")

    def script(self):
        self.start(autoplay=True)
        self.play(show(self.a))

        self.click("done", autoplay=True)
        self.play(show(self.b))
