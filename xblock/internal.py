"""
Internal machinery used to make building XBlock family base classes easier.
"""
import functools
import threading


class LazyClassProperty:
    """
    A descriptor that acts as a class-level @lazy.

    That is, it behaves as a lazily loading class property by
    executing the decorated method on first use and caching the result per class.
    Concurrent first reads may build it more than once; all get the first value cached.
    So the decorated method must not have side effects.

    There is deliberately no lock around the build. Creating an XBlock class reads these
    properties on its base classes (see _AutoNamedFieldsMetaclass), usually while its module
    is being imported. If a build held a lock and then imported that module, the two threads
    would deadlock.
    """
    def __init__(self, constructor):
        self.__constructor = constructor
        self.__cache = {}
        # The owners that the current thread is in the middle of building. This is per thread so
        # that only the thread running a constructor gets None for a re-entrant read, and any other
        # thread builds the value itself. A build is one synchronous call, so no other asyncio task
        # can run on this thread during it, which is why this doesn't need to be a ContextVar.
        self.__building = threading.local()
        functools.wraps(self.__constructor)(self)

    def __get__(self, instance, owner):
        if owner in self.__cache:
            return self.__cache[owner]
        building = self.__building.__dict__.setdefault('owners', set())
        # A constructor that iterates over members reads this property again; give it None.
        if owner in building:
            return None
        building.add(owner)
        try:
            value = self.__constructor(owner)
        finally:
            building.discard(owner)
        return self.__cache.setdefault(owner, value)


class_lazy = LazyClassProperty  # pylint: disable=invalid-name
