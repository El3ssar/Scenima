from scenima import *
from lib.labels import label


class First(Slide):
    title = "First"

    def objects(self):
        self.a = label("First slide")
        self.b = label("Second step")

    def layout(self):
        look(self.a, size=64, at=(960, 480), anchor="center")
        look(self.b, size=48, at=(960, 640), anchor="center", color=GREEN)

    def script(self):
        self.start(autoplay=True)
        self.play(show(self.a))

        self.click("more", autoplay=True)
        self.play(show(self.b))
