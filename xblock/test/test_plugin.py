"""
Test xblock/core/plugin.py
"""
from unittest.mock import patch, Mock
import pytest

from xblock.core import XBlock, XBlockAside
from xblock import plugin
from xblock.plugin import AmbiguousPluginError, AmbiguousPluginOverrideError, PluginMissingError


class AmbiguousBlock1(XBlock):
    """A dummy class to find as a plugin."""


class AmbiguousBlock2(XBlock):
    """A dummy class to find as a plugin."""


class UnambiguousBlock(XBlock):
    """A dummy class to find as a plugin."""


class OverriddenBlock(XBlock):
    """A dummy class to find as a plugin."""


class GoodAside(XBlockAside):
    """A dummy aside class to find as a plugin."""


@XBlock.register_temp_plugin(AmbiguousBlock1, "bad_block")
@XBlock.register_temp_plugin(AmbiguousBlock2, "bad_block")
@XBlock.register_temp_plugin(UnambiguousBlock, "good_block")
def test_ambiguous_plugins():
    # We can load ok blocks even if there are bad blocks.
    cls = XBlock.load_class("good_block")
    assert cls is UnambiguousBlock

    # Trying to load bad blocks raises an exception.
    expected_msg = (
        "Ambiguous entry points for bad_block: "
        "xblock.test.test_plugin.AmbiguousBlock1, "
        "xblock.test.test_plugin.AmbiguousBlock2"
    )
    with pytest.raises(AmbiguousPluginError, match=expected_msg):
        XBlock.load_class("bad_block")

    # We can use our own function as the select function.
    class MyOwnException(Exception):
        """We'll raise this from `boom`."""

    def boom(identifier, entry_points):
        """A select function to prove user-defined functions are called."""
        assert len(entry_points) == 2
        assert identifier == "bad_block"
        raise MyOwnException("This is boom")

    with pytest.raises(MyOwnException, match="This is boom"):
        XBlock.load_class("bad_block", select=boom)


@XBlock.register_temp_plugin(OverriddenBlock, "overridden_block", group='xblock.v1.overrides')
@XBlock.register_temp_plugin(UnambiguousBlock, "overridden_block")
def test_plugin_override():
    # Trying to load a block that is overridden returns the correct override
    override = XBlock.load_class("overridden_block")
    assert override is OverriddenBlock


@XBlock.register_temp_plugin(OverriddenBlock, "overridden_block", group='xblock.v1.overrides')
def test_plugin_override_missing_original():
    # Trying to override a block that has no original block should raise an error
    with pytest.raises(PluginMissingError, match="overridden_block"):
        XBlock.load_class("overridden_block")


@XBlock.register_temp_plugin(AmbiguousBlock1, "overridden_block", group='xblock.v1.overrides')
@XBlock.register_temp_plugin(AmbiguousBlock2, "overridden_block", group='xblock.v1.overrides')
@XBlock.register_temp_plugin(OverriddenBlock, "overridden_block")
def test_plugin_override_ambiguous():

    # Trying to load a block that is overridden, but ambigous, errors.
    expected_msg = (
        "Ambiguous entry points for overridden_block: "
        "xblock.test.test_plugin.AmbiguousBlock1, "
        "xblock.test.test_plugin.AmbiguousBlock2"
    )
    with pytest.raises(AmbiguousPluginOverrideError, match=expected_msg):
        XBlock.load_class("overridden_block")


def test_nosuch_plugin():
    # We can provide a default class to return for missing plugins.
    cls = XBlock.load_class("nosuch_block", default=UnambiguousBlock)
    assert cls is UnambiguousBlock

    # If we don't provide a default class, an exception is raised.
    with pytest.raises(PluginMissingError, match="nosuch_block"):
        XBlock.load_class("nosuch_block")


@XBlock.register_temp_plugin(UnambiguousBlock, "good_block")
@patch.object(XBlock, '_load_class_entry_point', Mock(side_effect=Exception))
def test_broken_plugin():
    plugins = XBlock.load_classes()
    assert not list(plugins)


@XBlock.register_temp_plugin(UnambiguousBlock, "good_block")
def test_load_classes_is_cached():
    load_class_entry_point = XBlock._load_class_entry_point  # pylint: disable=protected-access
    with patch.object(XBlock, '_load_class_entry_point', wraps=load_class_entry_point) as mock_load:
        first = list(XBlock.load_classes())
        # Every call gets the whole result, not an exhausted generator.
        second = list(XBlock.load_classes())
        # A cached result has no failures in it, so it's right for fail_silently=False too.
        loud = list(XBlock.load_classes(fail_silently=False))

    assert ("good_block", UnambiguousBlock) in first
    assert second == first
    assert loud == first
    # Only the first call loaded anything.
    assert mock_load.call_count == len(first)


@XBlock.register_temp_plugin(UnambiguousBlock, "good_block")
@XBlockAside.register_temp_plugin(GoodAside, "good_aside")
def test_load_classes_is_cached_per_plugin_type():
    block_classes = XBlock.load_classes()
    aside_classes = XBlockAside.load_classes()

    assert ("good_block", UnambiguousBlock) in block_classes
    assert ("good_aside", GoodAside) not in block_classes
    assert ("good_aside", GoodAside) in aside_classes
    assert ("good_block", UnambiguousBlock) not in aside_classes


@XBlock.register_temp_plugin(UnambiguousBlock, "good_block")
def test_load_classes_does_not_cache_failures():
    with patch.object(XBlock, '_load_class_entry_point', Mock(side_effect=ImportError)):
        assert XBlock.load_classes() == ()
    assert XBlock not in plugin.LOAD_CLASSES_CACHE

    # Once the import works, the class shows up and the result is cached.
    classes = XBlock.load_classes()
    assert ("good_block", UnambiguousBlock) in classes
    assert plugin.LOAD_CLASSES_CACHE[XBlock] is classes


@XBlock.register_temp_plugin(UnambiguousBlock, "good_block")
def test_load_classes_fail_loudly_is_not_cached():
    with patch.object(XBlock, '_load_class_entry_point', Mock(side_effect=ImportError)):
        with pytest.raises(ImportError):
            XBlock.load_classes(fail_silently=False)
    assert XBlock not in plugin.LOAD_CLASSES_CACHE


@patch.dict(plugin.LOAD_CLASSES_CACHE, clear=True)
def test_register_temp_plugin_resets_load_classes_cache():
    before = XBlock.load_classes()

    @XBlock.register_temp_plugin(UnambiguousBlock, "good_block")
    def load_with_temp_plugin():
        return XBlock.load_classes()

    assert ("good_block", UnambiguousBlock) not in before
    assert ("good_block", UnambiguousBlock) in load_with_temp_plugin()
    # Leaving the decorator brings back the cache from before it.
    assert XBlock.load_classes() is before


def _num_plugins_cached():
    """
    Returns the number of plugins that have been cached.
    """
    return len(plugin.PLUGIN_CACHE)


@XBlock.register_temp_plugin(AmbiguousBlock1, "ambiguous_block_1")
def test_plugin_caching():
    plugin.PLUGIN_CACHE = {}
    assert _num_plugins_cached() == 0

    XBlock.load_class("ambiguous_block_1")
    assert _num_plugins_cached() == 1

    XBlock.load_class("ambiguous_block_1")
    assert _num_plugins_cached() == 1


def _installed_entry_point(name, group, class_):
    """
    Returns a stand-in for an entry point that an installed distribution provides.
    """
    entry_point = Mock(group=group, load=Mock(return_value=class_))
    entry_point.name = name
    return entry_point


def _installed_entry_points():
    """
    Returns a stand-in for importlib.metadata.entry_points(), with two blocks installed and an override for one.
    """
    installed = {
        "xblock.v1": [
            _installed_entry_point("good_block", "xblock.v1", UnambiguousBlock),
            _installed_entry_point("overridden_block", "xblock.v1", OverriddenBlock),
        ],
        "xblock.v1.overrides": [
            _installed_entry_point("overridden_block", "xblock.v1.overrides", AmbiguousBlock1),
        ],
    }
    return Mock(side_effect=lambda group, name=None: [
        entry_point for entry_point in installed.get(group, []) if name in (None, entry_point.name)
    ])


@patch.dict(plugin.ENTRY_POINTS_CACHE, clear=True)
@patch.dict(plugin.PLUGIN_CACHE, clear=True)
def test_load_class_reads_each_entry_point_group_once():
    with patch("importlib.metadata.entry_points", _installed_entry_points()) as mock_entry_points:
        assert XBlock.load_class("good_block") is UnambiguousBlock
        # An installed override still wins over the entry point it overrides.
        assert XBlock.load_class("overridden_block") is AmbiguousBlock1
        with pytest.raises(PluginMissingError):
            XBlock.load_class("nosuch_block")

    # Three identifiers, but only one read of each group.
    groups_read = sorted(call.kwargs["group"] for call in mock_entry_points.call_args_list)
    assert groups_read == ["xblock.v1", "xblock.v1.overrides"]


@patch.dict(plugin.ENTRY_POINTS_CACHE, clear=True)
@patch.dict(plugin.LOAD_CLASSES_CACHE, clear=True)
def test_load_classes_reads_entry_points_once_when_a_plugin_is_broken():
    broken = _installed_entry_point("broken_block", "xblock.v1", AmbiguousBlock1)
    broken.load.side_effect = ImportError
    installed = [_installed_entry_point("good_block", "xblock.v1", UnambiguousBlock), broken]
    with patch("importlib.metadata.entry_points", Mock(side_effect=lambda group: installed)) as mock_entry_points:
        # The result isn't cached while a plugin is failing, but the entry points are.
        for _ in range(3):
            assert XBlock.load_classes() == (("good_block", UnambiguousBlock),)
        assert XBlock not in plugin.LOAD_CLASSES_CACHE
        assert mock_entry_points.call_count == 1

        # The import is retried on every call, so the plugin shows up once it works.
        assert broken.load.call_count == 3
        broken.load.side_effect = None
        assert XBlock.load_classes() == (("good_block", UnambiguousBlock), ("broken_block", AmbiguousBlock1))
        assert mock_entry_points.call_count == 1


@patch.dict(plugin.ENTRY_POINTS_CACHE, clear=True)
@patch.dict(plugin.PLUGIN_CACHE, clear=True)
def test_load_class_finds_every_installed_entry_point_with_a_name():
    entry_points = [
        _installed_entry_point("bad_block", "xblock.v1", AmbiguousBlock1),
        _installed_entry_point("good_block", "xblock.v1", UnambiguousBlock),
        _installed_entry_point("bad_block", "xblock.v1", AmbiguousBlock2),
    ]
    with patch("importlib.metadata.entry_points", Mock(side_effect=lambda group: entry_points)):
        with pytest.raises(AmbiguousPluginError) as exception_info:
            XBlock.load_class("bad_block")

    assert "AmbiguousBlock1" in exception_info.value.args[0]
    assert "AmbiguousBlock2" in exception_info.value.args[0]


@patch.dict(plugin.ENTRY_POINTS_CACHE, clear=True)
@patch.dict(plugin.PLUGIN_CACHE, clear=True)
def test_temp_plugins_load_while_entry_points_are_cached():
    with patch("importlib.metadata.entry_points", _installed_entry_points()):
        assert XBlock.load_class("good_block") is UnambiguousBlock

        @XBlock.register_temp_plugin(AmbiguousBlock2, "temp_block")
        def load_temp_plugin():
            return XBlock.load_class("temp_block")

        assert load_temp_plugin() is AmbiguousBlock2
        # Afterward the temporary plugin is gone and the installed one is still there.
        # Emptying PLUGIN_CACHE makes both lookups go back to the entry points.
        plugin.PLUGIN_CACHE.clear()
        with pytest.raises(PluginMissingError):
            XBlock.load_class("temp_block")
        assert XBlock.load_class("good_block") is UnambiguousBlock
