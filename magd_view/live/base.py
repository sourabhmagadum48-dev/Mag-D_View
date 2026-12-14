"""Hook for live sources. Live streaming is on hold: nothing here is used yet.

A live source runs in its own thread. The viewer will call list_channels()
once, start(), then read_block() in a loop, and stop() at the end. Each block
is appended to a ring buffer that the plot reads on a 50 ms timer.
"""
from abc import ABC, abstractmethod


class LiveSource(ABC):
    name = "live source"

    @abstractmethod
    def list_channels(self):
        """Return a list of io.base.ChanInfo."""

    @abstractmethod
    def start(self):
        ...

    @abstractmethod
    def read_block(self, timeout_s):
        """Return (first_sample_index, array shaped [channels, samples]) or None."""

    @abstractmethod
    def stop(self):
        ...
