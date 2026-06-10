0001 Plugin-provided runtime services via entry points
######################################################

Status
******

Proposed

Context
*******

XBlocks consume capabilities from their environment through *runtime
services*: a block declares ``@XBlock.needs("name")`` or
``@XBlock.wants("name")`` and calls ``self.runtime.service(self, "name")``.
The base ``Runtime.service()`` resolves the name against the ``_services``
dict that the runtime application populated at construction time.

This makes the *consumption* side of services fully generic, but the
*provision* side closed: only the application that instantiates the runtime
can decide which services exist.  In Open edX — by far the largest user of
this library — service wiring is hardcoded in several places
(``ModuleStoreRuntime`` service dicts for LMS/Studio/preview, and the
``if/elif`` chain in the newer ``XBlockRuntime``), and there is no supported
way for a separately installed package to offer a new service.

The need is real and recurring.  The motivating case is an AI-extensions
plugin that wants to offer an ``"ai_extensions.v1"`` service so that blocks like
ORA can call LLM workflows without pinning provider SDKs or importing plugin
internals (see the community thread in the References).  But the same gap
applies to any optional capability a pip-installed package might offer to
blocks: translation backends, proctoring integrations, institution-specific
storage, and so on.

Two facts about the existing design make this library the right place to
close the gap:

1. **The Open edX platform already resolves services through
   ``Runtime.service()``.**  ``ModuleStoreRuntime`` (LMS, Studio and preview)
   fills ``_services`` and delegates to the base method; ``XBlockRuntime``
   checks its own services first and then falls back to the same method.  A
   fallback added there reaches every platform runtime with a single
   change.

2. **The library already has the discovery machinery and the stated intent.**
   ``xblock/plugin.py`` loads XBlocks (``xblock.v1``) and asides
   (``xblock_asides.v1``) from entry points, with caching, ambiguity
   detection, and an ``.overrides`` group.  The reference ``Service`` class in
   ``xblock/reference/plugins.py`` has documented the goal for years: services
   should *"be able to load through Stevedore, and have a plug-in mechanism
   similar to XBlock."*

Decision
********

Add a third entry-point group to the XBlock framework, ``xblock.service.v1``,
and a fallback in ``Runtime.service()`` — the ``_load_service_from_entry_point``
method — that consults it.

A package provides a service by declaring::

    entry_points={
        "xblock.service.v1": [
            "my_service.v1 = my_package.services:MyService",
        ],
    }

where the entry-point name is the service name blocks declare with
``needs``/``wants``.  The name must end in the service's major API version,
``.v<N>`` with N >= 1; the runtime does not look up plugin services whose
name lacks it.  Resolution order in ``Runtime.service()`` becomes:

1. Reject undeclared requests (unchanged): a block that never declared the
   service still gets ``NoSuchServiceError``.
2. Return the runtime-provided service from ``_services`` if present
   (unchanged).
3. **New:** if the runtime has nothing and the name carries a major version,
   try
   ``_load_service_from_entry_point(block, service_name)``, which loads the
   provider class from the ``xblock.service.v1`` group and instantiates it as
   ``provider_class(xblock=block)``.
4. Apply ``need``/``want`` semantics to the result (unchanged): ``None`` for
   a wanted-but-absent service, ``NoSuchServiceError`` for a needed one.

Reasoning behind the specific choices
=====================================

**Why a fallback in the base class rather than a hook in each runtime.**
Placing the lookup after the ``_services`` miss, inside the one method every
runtime inherits, reaches the platform runtimes, and any other runtime that
falls back to it, with a single small change.  By default,
*runtime-provided services shadow plugin-provided ones*, so installing a
package does not replace ``user``, ``field-data``, ``i18n``, or any other
service the host application provides.
"Provided" is decided by key presence in ``_services``, not truthiness: an
explicit ``None`` means the runtime switched the service off (the Open edX LMS
does this for ``completion`` with anonymous users), and a plugin does not
bring it back.  This precedence keeps the change low-risk; whether plugins
may override host-provided services is left to the host application and can
be re-evaluated in the future.

**Why entry points rather than configuration.**  Entry points are how this
library already discovers XBlocks and asides, so providers and operators deal
with one consistent model: installing a package is the act that makes its
plugins available, and the trust decision is the install decision — exactly
as it is for XBlocks themselves.  A settings-based registry would be
runtime-application-specific (this library is not Django-bound) and would put
the burden of wiring on every operator instead of on the providing package.

**Why the existing ``Plugin`` loader.**  Reusing ``Plugin.load_class`` buys,
for free: per-process caching of hits *and misses* (steady-state cost of the
fallback is one dict lookup); loud ``AmbiguousPluginError`` when two installed
packages claim the same service name, instead of last-write-wins — the exact
failure mode that makes monkey-patching unacceptable; a deliberate
replacement mechanism, where a package registering under
``xblock.service.v1.overrides`` replaces another package's implementation of
the same service name; and ``register_temp_plugin`` for tests.

**Why ``provider_class(xblock=…)``.**  The provider is bound to the block
that requested it, the one piece of context every service needs.  Everything
else is reachable from it (the runtime as ``block.runtime``, the user through
the ``user`` service, the usage key, the learning context), and the contract
stays so small that providers do not need to import ``xblock`` at all.  Note that the
fallback returns an *instance*, never a class: some runtimes
(``ModuleStoreRuntime``) call callable services with ``(block)``, and a
class-valued service would be invoked accidentally.  Instantiation is
per-request for now; providers with expensive set-up are expected to cache it
themselves (module- or class-level), consistent with the long-standing
"don't over-initialize" guidance in ``reference/plugins.py``.  Memoizing per
``(runtime, service_name)`` in the base class is a possible follow-up once
real-world usage shows it is needed.

**Why a required major version in the service name.**  A plugin service is
a public API consumed by XBlocks its provider does not control.  Requiring a
``.v<N>`` suffix forces providers to be mindful of that API: whenever it
changes in a backwards-incompatible way, they must bump the version and
register the new API under a new name.  The ``v1`` in the
``xblock.service.v1`` group name versions a different contract, the one
between the runtime and providers (the group and
``provider_class(xblock=…)``).

**Why the ``needs``/``wants`` gate stays in front.**  The declaration check
runs before any entry-point lookup, so a plugin-provided service is only ever
handed to blocks that explicitly asked for it.  ``wants`` gives blocks a
portable soft-dependency: the same block works on installs with and without
the providing package, enabling features conditionally.

Rejected alternatives
=====================

* **Wiring extension points into each host-application runtime** (new
  ``openedx.*`` entry-point group, an ``XBLOCK_EXTRA_SERVICES`` Django
  setting, or an openedx-filters filter at resolution time) — all viable, but
  each covers only the call sites it patches, must be replicated for every
  current and future runtime, and lives in repositories whose architectural
  direction is to *shrink* their XBlock-runtime surface, not grow it.  These
  were prototyped and documented by the openedx-ai-extensions project (see
  References) before converging here.

Consequences
************

* Installed packages can provide named runtime services to consenting blocks
  in every runtime that uses the default resolution path.
* The service namespace becomes shared between runtime applications and
  installed packages.  Runtimes win by default, and duplicate provider claims
  fail loudly, but a future registry of well-known service names would help
  providers avoid accidental collisions.  The required version suffix also
  keeps plugin names from colliding with the unversioned names runtimes use.
* Providers take on a compatibility obligation: a backwards-incompatible
  change to a service API must ship under a new major version name.  The
  runtime can enforce that the suffix exists, not that providers honor it.
* Operators implicitly accept a package's service registrations by installing
  it, as with XBlocks.  If field experience shows a need for finer control, a
  block-list mechanism can be layered on without changing the provider
  contract.
* The behavior of every existing runtime and block is unchanged unless a
  package registering ``xblock.service.v1`` entry points is installed.

References
**********

* Community discussion: https://discuss.openedx.org/t/plugin-provided-xblock-runtime-services/18682
* Prior analysis and prototypes of the platform-side alternatives:
  ADR-0005 and ADR-0011 in https://github.com/openedx/openedx-ai-extensions
* Original pluggability intent: ``xblock/reference/plugins.py`` (``Service``
  docstring)
* Discovery machinery reused: ``xblock/plugin.py``
* Open edX platform ADR *Role of XBlocks* (scope reduction of the platform
  runtime): ``docs/decisions/0006-role-of-xblock.rst`` in edx-platform
