"""
Stop has to work while the app is waiting for a model or a web page. So the
waiting is done here: the work runs on a side thread, and Stop ends the wait
at once. Work that is left behind sees its Stop flag and gives up.
"""

import threading

CHECK_EVERY = 0.1  # seconds between looks at the Stop flag


class Stopped(BaseException):
    """The person pressed Stop. Not an Exception, so no "except Exception" swallows it."""


def wait_for(stop, work):
    """What work() returns, or Stopped as soon as the flag is set."""
    if stop.is_set():
        raise Stopped
    done, result, problem = threading.Event(), [], []

    def run():
        try:
            result.append(work())
        except BaseException as error:
            problem.append(error)
        finally:
            done.set()

    threading.Thread(target=run, daemon=True).start()
    while not done.wait(CHECK_EVERY):
        if stop.is_set():
            raise Stopped
    if problem:
        raise problem[0]
    return result[0]


class StoppableModel:
    """The turn's model, but every wait for it ends when Stop is pressed."""

    def __init__(self, llm, turn):
        self.llm, self.turn = llm, turn

    def __getattr__(self, name):  # limits and the rest
        return getattr(self.llm, name)

    def choose(self, *args, **kwargs):
        return wait_for(self.turn.stop, lambda: self.llm.choose(*args, **kwargs))

    def write(self, *args, **kwargs):
        return wait_for(self.turn.stop, lambda: self.llm.write(*args, **kwargs))

    def stream(self, *args, **kwargs):
        pieces, end, started = iter(self.llm.stream(*args, **kwargs)), object(), False
        while True:
            try:
                piece = wait_for(self.turn.stop, lambda: next(pieces, end))
            except Stopped:
                if started:
                    return  # what is already on the screen stays
                raise
            if piece is end:
                return
            started = True
            yield piece
