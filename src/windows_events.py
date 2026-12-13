"""Pure helpers for Windows device notification filtering and coalescing."""
def relevant_device(path):
    path=path.lower()
    return any('vid_1532&pid_'+pid+'&mi_00#' in path for pid in ('007b','007e'))

class Requests:
    def __init__(self):
        self.deadline=None
    def consume(self,events,now):
        forced=False
        for event in events:
            if event=='refresh': forced=True
            elif event=='device': self.deadline=now+.35
            elif event=='resume': self.deadline=now+.35
        invalidate=self.deadline is not None and now>=self.deadline
        if invalidate: self.deadline=None
        return forced,invalidate
