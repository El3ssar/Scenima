from scenima import *
from lib.helpers.shapes import badge


class Alpha(Slide):
    title = "Alpha"

    def objects(self):
        self.label = text("Alpha")

    def script(self):
        self.start()


class Beta(Slide):
    title = "Beta"

    def objects(self):
        self.badge = badge("β")

    def script(self):
        self.start()
