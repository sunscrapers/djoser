Emails
======

Explicit email support has been removed from djoser in 1.0.0.
It didn't make sense to handle such responsibility in a package, which should
simply provide an implementation of common authentication-related REST endpoints.

Email support is now handled with the `django-templated-mail <https://github.com/sunscrapers/django-templated-mail>`_
package.

Email classes can be overridden using `EMAIL setting <http://djoser.readthedocs.io/en/latest/settings.html#email>`_

Custom email templates can use Django's ``{% extends %}`` tag. Define the
``subject``, ``text_body``, or ``html_body`` blocks you need at the top level
of the base template, then override them or nest additional blocks inside
them in your layout.

If you need to customize the domain name in the email contents (fe. for user activation or password reset), see `EMAIL_FRONTEND_*` settings.
