# S3 fixture: a slide in the minimal spike language (scenima_spike). Positions are px on 1920 x 1080, origin top left.
from scenima_spike import Slide, box, formula, hide, look, move, show, text


class Probe(Slide):
    def objects(self):
        self.panel = box(width=400, height=200, color="#3366ff")
        self.title = text("Scenima")
        self.eq = formula(r"e^{i\pi} + 1 = 0")

    def layout(self):
        look(self.panel, at=(960, 540), anchor="center")
        look(self.title, at=(120, 100), size=48)
        look(self.eq, at=(120, 300), size=40)

    def script(self):
        self.start()
        self.play(show(self.panel), show(self.title))
        self.click("formula")
        self.play(show(self.eq), move(self.panel, dx=200, dy=-100))
        self.click("bye")
        self.play(hide(self.title))
