0003 XBlock Theming
###################

Status
******

Proposed


Context
*******

XBlocks are well-isolated from most of the platform's changes, and are built in such a way that they do not need to watch close changes in upstream libraries in order to continue operating. One area of the platform that has constantly changed is theming. This results in a functionality gap for XBlocks-- unless special work is done, they will not look like the rest of the Open edX Platform. If an operator deploys a theme, the amount of additional CSS work required to make XBlocks respect that theme on any level is incredibly high.

There is no present means of providing theming data to the frontend. Of particular concern is that changing our method of theming the platform should not render existing XBlocks unusable.


Decision
********

To generate the theming configuration, a function is added to the XBlock runtime, ``theme_configuration``, which accepts a version number. The runtime can then produce a configuration compatible for that version string, or it will return None. This ADR does not contemplate theming data directly provided by the frontend runtime, but leaves it as an area for future innovation. If backend theme configuration is altogether abandoned, this function can remain and return None without breaking existing blocks, and those blocks will load the default Paragon theming.

As an example, were the first version released using the configuration we use today::

    >>> runtime.theme_configuration(1)
    {
      "version": 1,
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

Versions will be incremented each time a breaking change is introduced by the configuration. Intermediate values may be used for development or experimental versions, but full number increments are reserved for platform releases that include finalized breaking changes.

This value will be passed as a key named ``theme`` in the ``config`` argument to ``createXBlockRoot``, which will use the configuration to apply the theme.


Reasoning behind the specific choices
=====================================

Use of a version string to determine the theming configuration format allows for an implementation which may serve several versions of XBlocks if desired, continues to work even if we switch versioning schemas (a relevant fact now that we are reaching the end of the alphabet), and allows for experimental versions as needed.

Using the backend to provide theming information allows for minimal modification to the XBlock runtime.


Rejected Alternatives
=====================

Provide Theming information from the Frontend Base Context
----------------------------------------------------------

This decision does not prevent the frontend from providing theming information in the future. Such an improvement is encouraged and desired down the line. However, it will almost certainly require significant changes to allow communication of this information from the frontend base to the XBlocks, and will require versioning and ossifying the communication protocol. Rather than commit to a large modification, we commit to a modest one at this time.


Consequences
************

The backend runtime will be minimally modified with one additional function, which has a path to vestigiality.

XBlocks developed using this tooling will work even if theming significantly changes.

The backend will need to be provided a copy of the frontend theming configuration for XBlocks to take advantage of theming, until a frontend-only method of supplying theme information is developed.

XBlocks can respect the theme of the platform, as long as they are reasonably maintained. They will fall back to a serviceable default theme if theming changes.
