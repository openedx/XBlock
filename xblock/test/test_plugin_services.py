"""
Tests for runtime services provided by installed packages via the
``xblock.service.v1`` entry-point group.
"""
import pytest

from xblock.core import XBlock
from xblock.exceptions import NoSuchServiceError
from xblock.fields import ScopeIds
from xblock.runtime import ServiceProvider
from xblock.test.tools import TestRuntime


class DummyAIService:
    """A service provider class, as a plugin package would define it."""

    def __init__(self, xblock):
        self.xblock = xblock

    def run_profile(self, profile_id, user_input):
        """A representative service method."""
        return f"ran {profile_id} with {user_input!r}"


@XBlock.wants('ai_extensions.v1')
class WantsAIBlock(XBlock):
    """An XBlock that can optionally use the ai_extensions service."""


@XBlock.needs('ai_extensions.v1')
class NeedsAIBlock(XBlock):
    """An XBlock that requires the ai_extensions service."""


def make_block(block_class, runtime=None):
    """Construct a block of `block_class` in a fresh TestRuntime."""
    runtime = runtime or TestRuntime()
    return runtime.construct_xblock_from_class(
        block_class, ScopeIds('user', 'test', 'def_id', 'usage_id'),
    )


@ServiceProvider.register_temp_plugin(
    DummyAIService, identifier='ai_extensions.v1', group='xblock.service.v1',
)
def test_plugin_service_loaded_from_entry_point():
    block = make_block(WantsAIBlock)
    service = block.runtime.service(block, 'ai_extensions.v1')
    assert isinstance(service, DummyAIService)
    assert service.xblock is block
    assert service.run_profile('profile-1', 'hi') == "ran profile-1 with 'hi'"


@ServiceProvider.register_temp_plugin(
    DummyAIService, identifier='ai_extensions.v1', group='xblock.service.v1',
)
def test_runtime_service_shadows_plugin_service():
    sentinel = object()
    runtime = TestRuntime(services={'ai_extensions.v1': sentinel})
    block = make_block(WantsAIBlock, runtime=runtime)
    assert block.runtime.service(block, 'ai_extensions.v1') is sentinel


@ServiceProvider.register_temp_plugin(
    DummyAIService, identifier='ai_extensions.v1', group='xblock.service.v1',
)
def test_runtime_none_service_disables_plugin_service():
    wants_block = make_block(
        WantsAIBlock, runtime=TestRuntime(services={'ai_extensions.v1': None}),
    )
    assert wants_block.runtime.service(wants_block, 'ai_extensions.v1') is None

    needs_block = make_block(
        NeedsAIBlock, runtime=TestRuntime(services={'ai_extensions.v1': None}),
    )
    with pytest.raises(NoSuchServiceError):
        needs_block.runtime.service(needs_block, 'ai_extensions.v1')


def test_missing_plugin_service_wanted_returns_none():
    block = make_block(WantsAIBlock)
    assert block.runtime.service(block, 'ai_extensions.v1') is None


def test_missing_plugin_service_needed_raises():
    block = make_block(NeedsAIBlock)
    with pytest.raises(NoSuchServiceError):
        block.runtime.service(block, 'ai_extensions.v1')


@ServiceProvider.register_temp_plugin(
    DummyAIService, identifier='ai_extensions.v1', group='xblock.service.v1',
)
def test_undeclared_plugin_service_still_raises():
    block = make_block(XBlock)  # declares neither needs nor wants
    with pytest.raises(NoSuchServiceError):
        block.runtime.service(block, 'ai_extensions.v1')


class ReplacementAIService(DummyAIService):
    """A provider from a second package that deliberately replaces the first."""


@ServiceProvider.register_temp_plugin(
    DummyAIService, identifier='ai_extensions.v1', group='xblock.service.v1',
)
@ServiceProvider.register_temp_plugin(
    ReplacementAIService, identifier='ai_extensions.v1', group='xblock.service.v1.overrides',
)
def test_overrides_group_replaces_existing_plugin_service():
    block = make_block(WantsAIBlock)
    service = block.runtime.service(block, 'ai_extensions.v1')
    assert isinstance(service, ReplacementAIService)


@XBlock.wants('ai_extensions')
class WantsUnversionedAIBlock(XBlock):
    """An XBlock that asks for a plugin service without a major version."""


@ServiceProvider.register_temp_plugin(
    DummyAIService, identifier='ai_extensions', group='xblock.service.v1',
)
def test_unversioned_plugin_service_name_is_not_loaded():
    block = make_block(WantsUnversionedAIBlock)
    assert block.runtime.service(block, 'ai_extensions') is None


@pytest.mark.parametrize('name', ['ai_extensions.v0', 'ai_extensions.v', 'ai_extensions.v1a', '.v1'])
def test_malformed_version_suffix_is_not_loaded(name):
    @XBlock.wants(name)
    class MalformedBlock(XBlock):
        """An XBlock that asks for a service with a malformed version suffix."""

    @ServiceProvider.register_temp_plugin(DummyAIService, identifier=name, group='xblock.service.v1')
    def check():
        block = make_block(MalformedBlock)
        assert block.runtime.service(block, name) is None

    check()


class DummyAIServiceV2:
    """A backwards-incompatible v2 of the service, registered alongside v1."""

    def __init__(self, xblock):
        self.xblock = xblock

    def run_profile(self, profile_id, user_input, model):
        """The v2 signature adds a required argument."""
        return f"ran {profile_id} on {model} with {user_input!r}"


@XBlock.wants('ai_extensions.v1')
@XBlock.wants('ai_extensions.v2')
class WantsBothVersionsBlock(XBlock):
    """An XBlock that can use either major version of the service."""


@ServiceProvider.register_temp_plugin(
    DummyAIService, identifier='ai_extensions.v1', group='xblock.service.v1',
)
@ServiceProvider.register_temp_plugin(
    DummyAIServiceV2, identifier='ai_extensions.v2', group='xblock.service.v1',
)
def test_major_versions_are_served_side_by_side():
    block = make_block(WantsBothVersionsBlock)
    assert isinstance(block.runtime.service(block, 'ai_extensions.v1'), DummyAIService)
    assert isinstance(block.runtime.service(block, 'ai_extensions.v2'), DummyAIServiceV2)
