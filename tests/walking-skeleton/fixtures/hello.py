from scenima import *


class Hello(Slide):
    title = "Hello"

    def objects(self):
        self.greeting = text("Hello, Scenima")
        self.mark = formula(x="x", eq="=", one="1")

    def layout(self):
        look(self.greeting, size=72, at=(960, 480), anchor="center")
        look(self.mark, size=60, at=(960, 640), anchor="center")

    def script(self):
        self.start(autoplay=True)
        self.play(show(self.greeting))

        self.click("formula", autoplay=True)
        self.play(show(self.mark, rise=10))

    def speaker_notes(self):
        self.notes(start="Hello.", formula="A formula.")
