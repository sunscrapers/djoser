import copy
import pickle
import re
from unittest import mock
from unittest.mock import patch, Mock

from djoser.email import BaseDjoserEmail, BaseEmailMessage, ActivationEmail
from djoser.conf import settings as djoser_settings
import pytest


def test_base_email_message_with_template_name():
    custom_template = "custom_template.html"
    email = BaseEmailMessage(template_name=custom_template)
    assert email.template_name == custom_template


def test_email_renders_inherited_template_blocks(settings, mailoutbox):
    templates = {
        "base.html": (
            "{% block subject %}Account notification{% endblock %}"
            "{% block text_body %}Hello {{ recipient }}{% endblock %}"
            "{% block html_body %}<main>"
            "{% block content %}{% endblock %}</main>{% endblock %}"
        ),
        "layout.html": (
            '{% extends "base.html" %}'
            "{% block subject %}{{ block.super }}: update{% endblock %}"
        ),
        "notification.html": (
            '{% extends "layout.html" %}'
            "{% block content %}<p>Hello {{ recipient }}</p>{% endblock %}"
        ),
    }
    settings.TEMPLATES = [
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "OPTIONS": {
                "loaders": [("django.template.loaders.locmem.Loader", templates)]
            },
        }
    ]
    email = BaseEmailMessage(
        template_name="notification.html", context={"recipient": "Alice"}
    )

    email.send(["alice@example.com"])

    message = mailoutbox[0]
    assert message.subject == "Account notification: update"
    assert message.body == "Hello Alice"
    assert message.alternatives == [("<main><p>Hello Alice</p></main>", "text/html")]


def test_attach_body_html_only():
    email = BaseEmailMessage()
    # Use reflection to set html attribute
    object.__setattr__(email, "html", "<h1>HTML Content</h1>")
    object.__setattr__(email, "body", None)
    email._attach_body()
    assert email.body == "<h1>HTML Content</h1>"
    assert email.content_subtype == "html"


def test_activation_email_with_custom_template(user):
    request = Mock()
    context = {"user": user}
    custom_template = "custom_activation.html"

    email = ActivationEmail(
        request=request, context=context, template_name=custom_template
    )
    assert email.template_name == custom_template


@pytest.mark.django_db
class TestDjoserEmail:
    def test_base_djoser_email_get_context_data_with_no_settings_uses_defaults(
        self, djoser_settings
    ):
        djoser_settings.clear()
        base_djoser_email = BaseDjoserEmail()
        context_produced_without_settings = base_djoser_email.get_context_data()
        default_context = super(BaseDjoserEmail, base_djoser_email).get_context_data()
        default_context.pop("view")
        assert context_produced_without_settings == default_context

    def test_base_djoser_email_get_context_data_overrides_defaults_correctly(
        self, djoser_settings
    ):
        djoser_settings["EMAIL_FRONTEND_DOMAIN"] = "my_domain"
        djoser_settings["EMAIL_FRONTEND_SITE_NAME"] = "my_site_name"
        djoser_settings["EMAIL_FRONTEND_PROTOCOL"] = "https"

        base_djoser_email = BaseDjoserEmail()
        context_produced_using_settings = base_djoser_email.get_context_data()
        assert context_produced_using_settings.get("domain") == "my_domain"
        assert context_produced_using_settings.get("site_name") == "my_site_name"
        assert context_produced_using_settings.get("protocol") == "https"

    def test_all_emails_can_be_pickled(self, djoser_settings, user):
        djoser_settings["EMAIL_FRONTEND_DOMAIN"] = "my_domain"
        djoser_settings["EMAIL_FRONTEND_SITE_NAME"] = "my_site_name"
        djoser_settings["EMAIL_FRONTEND_PROTOCOL"] = "https"

        email_cls_keys = list(djoser_settings.EMAIL.keys())
        request = mock.MagicMock()
        for email_cls_key in email_cls_keys:
            email_class = getattr(djoser_settings.EMAIL, email_cls_key)
            email = email_class(request=request, context={"user": user})
            # not raises
            ctx = email.get_context_data()
            copy.deepcopy(ctx)
            pickle.dumps(ctx)


@pytest.mark.django_db
class TestEmailRender:
    @pytest.fixture
    @patch("djoser.email.get_current_site")
    def mail_kwargs(self, get_current_site, user):
        site = mock.MagicMock()
        site.id = 1
        site.name = "Example"
        site.domain = "example.com"
        get_current_site.return_value = site
        request = mock.MagicMock()
        request.get_host.return_value = "my_host"

        return {"request": request, "context": {"user": user}}

    def test_activation(self, mail_kwargs):
        email_class = djoser_settings.EMAIL.activation
        email = email_class(**mail_kwargs)
        email.render()

        pattern = r"""You're receiving this email because you need to finish activation process on my_host\.

Please go to the following page to activate account:
https:\/\/my_host\/#\/activate\/.*

Thanks for using our site!

The my_host team"""  # noqa: E501
        assert re.match(pattern, email.body, re.DOTALL) is not None

    def test_confirmation(self, mail_kwargs):
        email_class = djoser_settings.EMAIL.confirmation
        email = email_class(**mail_kwargs)
        email.render()

        pattern = r"""Your account has been created and is ready to use!

Thanks for using our site!

The my_host team"""
        assert re.match(pattern, email.body, re.DOTALL) is not None

    def test_password_reset(self, mail_kwargs, user):
        email_class = djoser_settings.EMAIL.password_reset
        email = email_class(**mail_kwargs)
        email.render()

        pattern = r"""You're receiving this email because you requested a password reset for your user account at my_host.

Please go to the following page and choose a new password:
https:\/\/my_host\/#\/password\/.*
Your username, in case you've forgotten: {username}

Thanks for using our site!

The my_host team""".format(  # noqa: E501
            username=user.username
        )
        assert re.match(pattern, email.body, re.DOTALL) is not None

    def test_password_changed_confirmation(self, mail_kwargs):
        email_class = djoser_settings.EMAIL.password_changed_confirmation
        email = email_class(**mail_kwargs)
        email.render()

        pattern = r"""Your password has been changed!

Thanks for using our site!

The my_host team"""
        assert re.match(pattern, email.body, re.DOTALL) is not None

    def test_username_changed_confirmation(self, mail_kwargs):
        email_class = djoser_settings.EMAIL.username_changed_confirmation
        email = email_class(**mail_kwargs)
        email.render()

        pattern = r"""Your username has been changed!

Thanks for using our site!

The my_host team"""
        assert re.match(pattern, email.body, re.DOTALL) is not None

    def test_username_reset(self, mail_kwargs, user):
        email_class = djoser_settings.EMAIL.username_reset
        email = email_class(**mail_kwargs)
        email.render()

        pattern = r"""You're receiving this email because you requested a username reset for your user account at my_host.

Please go to the following page and choose a new username:
https:\/\/my_host\/#\/username\/reset\/confirm\/.*
Your username, in case you've forgotten: {username}

Thanks for using our site!

The my_host team""".format(  # noqa: E501
            username=user.username
        )
        assert re.match(pattern, email.body, re.DOTALL) is not None
