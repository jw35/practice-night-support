from django.conf import settings
from django.core.mail import mail_managers
from django.middleware.common import BrokenLinkEmailsMiddleware
from django.http import HttpResponseForbidden
from django.urls import is_valid_path

from ipaddress import ip_address, ip_network
from urllib.parse import urlparse

from ipware import get_client_ip

class ClientIPMiddleware:

    """
    From https://github.com/un33k/django-ipware

    Get best-guess client IP address even through proxies

    Used by `MyBrokenLinkEmailsMiddleware` and `BlockIPMiddleware` below
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.client_ip, request.client_ip_routable = get_client_ip(request)
        return self.get_response(request)

class MyBrokenLinkEmailsMiddleware(BrokenLinkEmailsMiddleware):

    """
    Subclass of the standard 'BrokenLinkEmailsMiddleware' that additionally
    ignores  non-internal requests and gets IP address from X-Forwarded_for
    """

    def process_response(self, request, response):
        """Send broken link emails for relevant 404 NOT FOUND responses."""
        """Code copied from standard BrokenLinkEmailsMiddleware"""
        if response.status_code == 404 and not settings.DEBUG:
            domain = request.get_host()
            path = request.get_full_path()
            referer = request.META.get("HTTP_REFERER", "")

            if not self.is_ignorable_request(request, path, domain, referer):
                ua = request.META.get("HTTP_USER_AGENT", "<none>")
                x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
                ip = request.client_ip
                mail_managers(
                    "Broken %slink on %s"
                    % (
                        (
                            "INTERNAL "
                            if self.is_internal_request(domain, referer)
                            else ""
                        ),
                        domain,
                    ),
                    "Referrer: %s\nRequested URL: %s\nUser agent: %s\n"
                    "IP address: %s\n" % (referer, path, ua, ip),
                )
        return response

    def is_ignorable_request(self, request, uri, domain, referer):
        """
        Return True if the given request came from one of our
        pages - not from some other server and not apparently
        from a non-existent page on our server.
        """

        # Nothing we can do unless referer is set
        if referer:

            # Ignore requests from elsewhere
            if not self.is_internal_request(domain, referer):
                return True;

            # Ignore requests where the referer (if necessary with a
            # trailing slash added) isn't actually one of our URLs
            referer_path = urlparse(referer).path
            urlconf = getattr(request, "urlconf", None)

            ours = is_valid_path(referer_path, urlconf)
            if not ours and settings.APPEND_SLASH and not referer_path.endswith("/"):
                ours = is_valid_path("%s/" % referer_path, urlconf)

            if not ours:
                return True

        # Also return true if the requested URI is one of a list of common probe targets
        if request.get_full_path() in getattr(settings, "COMMON_PROBE_TARGETS", []):
            return True


        # Otherwise devolve to the standard code
        return BrokenLinkEmailsMiddleware.is_ignorable_request(self, request, uri, domain, referer)

# Copied in a hurry from https://medium.com/@chko/how-to-block-malicious-ips-in-django-with-middleware-c60651963b64
# List in settings as BLOCKED_IPS

class BlockIPMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        client = ip_address(request.client_ip)

        for blocked in getattr(settings, "BLOCKED_IPS", []):
            if client in ip_network(blocked):
                return HttpResponseForbidden("Access Denied")

        return self.get_response(request)
