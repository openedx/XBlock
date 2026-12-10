"""Tests of the xblock.internal module."""
import threading
from unittest import TestCase

from xblock.internal import class_lazy


class TestLazyClassProperty(TestCase):
    """
    Tests of @class_lazy.
    """
    class Base:
        """Test class that uses @class_lazy."""
        @class_lazy
        def isolated_dict(cls):  # pylint: disable=no-self-argument
            "Return a different dict for each subclass."
            return {}

    class Derived(Base):
        """Test class that inherits a @class_lazy definition."""

    def test_isolation(self):
        self.assertEqual({}, self.Base.isolated_dict)
        self.assertEqual({}, self.Derived.isolated_dict)
        self.assertIsNot(self.Base.isolated_dict, self.Derived.isolated_dict)

    def test_read_while_another_thread_builds(self):
        """
        A thread that reads a property while another thread is building it gets a real value.

        Thread A is held inside the first build of Base.names. Thread B then reads Derived.names,
        which reads Base.names. B doesn't wait for A: it builds Base.names itself and caches it.
        When A is released, it gets the list that B cached, and its own is dropped.
        """
        entered, release = threading.Event(), threading.Event()

        class Base:
            """Builds from its bases, like `fields`."""
            @class_lazy
            def names(cls):  # pylint: disable=no-self-argument
                "Block the first build of Base until released."
                if cls is Base and not entered.is_set():
                    entered.set()
                    release.wait(5)
                names = []
                for base in cls.mro()[1:]:  # pylint: disable=no-member
                    names.extend(getattr(base, 'names', []))
                return names + [cls]

        class Derived(Base):
            """Reads Base.names while building."""

        results = {}
        thread_a = threading.Thread(target=lambda: results.update(a=Base.names))
        thread_b = threading.Thread(target=lambda: results.update(b=Derived.names, b_base=Base.names))
        thread_a.start()
        self.assertTrue(entered.wait(5))
        thread_b.start()
        thread_b.join(5)
        release.set()
        thread_a.join(5)

        self.assertEqual([Base, Derived], results.get('b'))
        self.assertEqual([Base], results.get('a'))
        self.assertIs(Base.names, results.get('a'))
        self.assertIs(results.get('b_base'), results.get('a'))
        self.assertEqual([Base, Derived], Derived.names)

    def test_failed_build_is_retried(self):
        calls = []

        class Flaky:
            """Its first build raises."""
            @class_lazy
            def value(cls):  # pylint: disable=no-self-argument
                "Raise on the first call only."
                calls.append(cls)
                if len(calls) == 1:
                    raise ValueError
                return {}

        with self.assertRaises(ValueError):
            Flaky.value  # pylint: disable=pointless-statement
        self.assertEqual({}, Flaky.value)
