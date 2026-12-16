0002 Support for React, Paragon, and Theming
######################################################

Status
******

Proposed


Context
*******

XBlocks are one of the last remaining areas of the platform which use Django templates for rendering. As self-contained plugins, this offers great isolation and allows for stable behavior with minimal modification needed across platform versions. It is technically possible to use whatever frontend utilities you wish to in order to build an XBlock. In practice, doing so with anything other than Django templates and JQuery is an uphill struggle.

Use of Django templates for rendering leaves much to be desired for developer experience. It forgoes the richness and idiomacy of more modern tooling and JavaScript libraries such as React. Further, the rest of the platform has moved on to these more modern methods of frontend development, leaving XBlock development frozen in amber.

This has consequences not only for developer experience, but also for user experience. Without the ability to use modern frontend tooling, XBlocks must either perform heroic feats of remediation to make their interfaces feel modern, or they must relegate themselves to legacy libraries and tooling. The effort put toward libraries like Paragon, and the extensive work to introduce theming and design tokens, is cast aside. Accessibility suffers, and a disjointed experience arises.


Decision
********

We will provide an NPM library, ``@openedx/xblock-react-utils``, to bridge the gap between the XBlock rendering environment and modern tooling, and create a revised XBlock template to start new XBlock developers off on the right foot. The XBlock rendering system is, in fact, tooling agnostic: Django templates are the convention but any frontend rendering system could be used, if initialized properly, as the Web Fragments system allows the loading of arbitrary JavaScript.

This library will render XBlocks in a shadow root, improving the isolation of styling within the block, and reducing collisions with the currently injected styles the backend provides. It will also provide helpful wrappers and hooks for use in the XBlock runtime, and it will provide testing utilities. It will load the paragon base CSS from CDN by default, ensuring that even if the platform changes theming systems, the blocks will continue to render sensibly.

The default XBlock template will incorporate React and Paragon alongside this new library, using a bundler (Vite) to build the compiled result. This will allow the XBlock to initialize itself in a self-contained manner as all XBlocks do, while enabling modern React-based tooling. It will not break existing XBlocks, as the fundamental rendering code paths will not change.

The library will provide a ``createXBlockRoot`` function, which will accept optional theming information provided by the backend, and apply it inside of the shadow DOM. This backend theming information will be versioned, and if the backend is no longer able to produce a compatible theming configuration, the library will fall back to the standard CSS from Paragon.

To generate the theming configuration, a function is added to the XBlock runtime, ``theme_configuration``, which accepts a version string. The runtime can then produce a configuration compatible for that version string, or it will return None. This ADR does not contemplate theming data directly provided by the frontend runtime, but leaves it as an area for future innovation. If backend theme configuration is altogether abandoned, this function can remain and return None without breaking existing blocks, and those blocks will load the default Paragon theming.

As an example, were this feature to land in the upcoming `willow` release::

    >>> runtime.theme_configuration("willow")
    {
      "version": "willow",
      "core": {
        "url": "https://cdn.jsdelivr.net/npm/@my-org/theme-package@1.0.0/dist/core.min.css",
      },
      "defaults": {
        "light": "light",
      },
      "variants": {
      "light": {
        "url": "https://cdn.jsdelivr.net/npm/@my-org/theme-package@1.0.0/dist/light.min.css",
      },
    }

Version strings, by convention, will be the last release version which introduces a breaking change in the theming configuration.

Reasoning behind the specific choices
=====================================

The general contract of XBlock development is 'XBlocks should continue to work with little to no change if using the provided APIs.' This approach keeps that contract intact. Using CDN fallbacks for theming and allowing, but not requiring, the backend to provide theming configuration keeps that promise. While it is possible, and in fact likely, that theming configuration will change over time, such changes will not make a block unusable.

Use of a version string to determine the theming configuration format allows for an implementation which may serve several versions of XBlocks if desired, continues to work even if we switch versioning schemas (a relevant fact now that we are reaching the end of the alphabet), and allows for experimental versions as needed.

Use of a shadow root for embedding the styles allows much of the isolation which might otherwise require an iFrame, but without requiring the overhead, and while still allowing some degree of crossover where deliberately permitted. It allows for better isolation from styles that must be retained to keep old blocks working, but which interfere with purposefully designed blocks.

The creation of an 'xblock-react-utils' library creates a paved path for consistent behavior in XBlocks and encourages use of our preferred frontend tooling. It provides functionality that has been honed from practical use of React in XBlocks, and includes utilities that bridge old-style frontend development to newer tools, such as the ``callServer`` function, which wraps the studio-modified JQuery to allow for its use in asynchronous contexts. Similarly, it provides useful mocking utilities that allow for frontend testing of XBlocks, which has been thorny at the best of times.

Having each XBlock build its own bundles and include them ensures portability and makes sure that system library changes do not impact XBlock functionality.


Rejected alternatives
=====================

Entirely Replace XBlocks with a new Extension API
-------------------------------------------------

This is not truly rejected, but is included for context. Replacement of XBlocks with some new alternative is still on the table, and is orthogonal to this proposal. In the meantime, XBlocks have room for pragmatic improvement. There is something to be said for the idea that keeping XBlock development high-friction will motivate their replacement. That something is this:

If it were sufficient, we'd have done it already.

The finer details of performing such a move have been suggested over many years, and have yet to gain traction in terms of funding and specifics. It is still a long term goal of the project, as these improvements do not address the larger issues of security, sandboxing, and performance that XBlocks retain. Nothing here prevents such a solution from being implemented, but it does allow us to make better use of the tools we have today.


Factor out Libraries for Named-Release snapshots
------------------------------------------------

A prototype was built to factor out libraries such as React and Paragon for XBlocks, so they could be imported using ECMAScript modules, in order to get bundle savings. However, the difference between including these libraries and not including them proved proportionally quite small, due to tree-shaking already provided by Vite. The result was that unless there were a sizable number of independent custom XBlocks, the transfer savings would be net negative, with larger downloads due to the fact the full libraries would need to be pulled, as the platform would not know what a client XBlock would need.

Further complications arose in factoring out these libraries: Identitary values, such as React context symbols, were different if both the platform supplied versions and a third party library used them. For instance, if we provided react-intl, and a library used by the XBlock also used react-intl, a Provider component constructed for the platform’s version would not be recognized by the third party’s version, and vice versa.

In theory, many of these issues could be resolved with very attentive build configurations using Vite and other scripting. However, this is brittle, and the number of libraries which would need to be modified kept growing the more we looked. This would be a maintenance nightmare.


Use Frontend Plugins for XBlocks
--------------------------------

This is possible to do, but means that an XBlock is no longer one installable package: It must be distributed as an NPM package and a backend Python block. In practice, this will mean that well-formed XBlocks will be three packages: A Python package, an NPM package, and a Tutor package to install the other two. This increases the complexity of installing and developing XBlocks tremendously.

It also means that ongoing functionality of these XBlocks will become much more tied to versions than they are presently. Most XBlocks ‘just work’ across platform versions unless they are doing something very special on the backend. Now, changes in the frontend will also have outsized effect on XBlocks as the rendering will be done within the primary execution context of the frontend application, rather than in its own rendering context.

For some included blocks, such as those in the `core repository <https://github.com/open-craft/xblocks-core/>`__, this course of action may still be the best one long-term. However, for third party blocks, the required upkeep is prohibitive. Even with some internal blocks, this methodology may prove useful as a stop-gap until such an avenue arrives (for example, the Audio XBlock, the Image Hotspot XBlock, and others), and most of the code would be easily migrated.


Provide Theming information from the Frontend Base Context
----------------------------------------------------------

This decision does not prevent the frontend from providing theming information in the future. Such an improvement is encouraged and desired down the line. However, it will almost certainly require significant changes to allow communication of this information from the frontend base to the XBlocks, and will require versioning and ossifying the communication protocol. Rather than commit to a large modification, we commit to a modest one at this time.


Consequences
************

XBlock development will have a paved path to building React and Paragon based interfaces.

Existing XBlocks will not be affected in any way. They will continue to work as they always have.

XBlocks developed using this tooling will work even if Paragon and React are abandoned by the rest of the platform.

XBlocks will have some redundant information included in each bundle.


References
**********

* `Complementary Product Proposal <https://openedx.atlassian.net/wiki/spaces/OEPM/pages/6574833665/Proposal+Update+XBlock+Examples+Templates+and+Documentation+to+be+React+and+Paragon-based>`__
* `Pull Request for this ADR <https://github.com/openedx/XBlock/pull/981>`__
* `Pull Request for a revised XBlock Template <https://github.com/openedx/xblock-sdk/pull/560>`__
