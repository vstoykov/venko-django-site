from datetime import UTC, datetime

from django.http import Http404, HttpResponse, HttpResponseNotAllowed
from django.test import RequestFactory, TestCase, override_settings
from django.views.decorators.http import require_safe

from venelin import api
from venelin.gallery import ajax


class APITests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_gallery_ajax_reexports(self):
        self.assertIs(ajax.JSON_CONTENT_TYPE, api.JSON_CONTENT_TYPE)
        self.assertIs(ajax.JSONResponseMixin, api.JSONResponseMixin)
        self.assertIs(ajax.JSONResponse, api.JSONResponse)
        self.assertIs(ajax.JSONResponseBadRequest, api.JSONResponseBadRequest)
        self.assertIs(ajax.json_view, api.json_view)

    @override_settings(DEBUG=False)
    def test_json_response_serializes_datetime_and_unicode(self):
        dt = datetime(2026, 11, 29, 20, 0, tzinfo=UTC)
        response = api.JSONResponse({'title': 'Кирилица', 'created': dt})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], api.JSON_CONTENT_TYPE)
        self.assertIn('Кирилица', response.content.decode('utf-8'))
        self.assertEqual(
            response.content.decode('utf-8'),
            '{"title": "Кирилица", "created": "2026-11-29T20:00:00Z"}',
        )

    def test_json_response_bad_request(self):
        response = api.JSONResponseBadRequest({'errors': ['bad']})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response['Content-Type'], api.JSON_CONTENT_TYPE)

    def test_json_view_handles_dict_http_response_404_and_405(self):
        @api.json_view
        def dict_view(request):
            return {'ok': True}

        @api.json_view
        def passthrough_view(request):
            return HttpResponse('plain', content_type='text/plain')

        @api.json_view
        def missing_view(request):
            raise Http404('Item missing')

        @api.json_view
        @require_safe
        def safe_view(request):
            return {'ok': True}

        req = self.factory.get('/')
        self.assertEqual(dict_view(req).status_code, 200)
        self.assertEqual(passthrough_view(req).content, b'plain')

        not_found = missing_view(req)
        self.assertEqual(not_found.status_code, 404)
        self.assertEqual(
            not_found.content.decode('utf-8').replace('\n', '').replace(' ', ''),
            '{"errors":[{"code":"NOTFOUND","description":"Itemmissing"}]}',
        )

        not_allowed = safe_view(self.factory.post('/'))
        self.assertEqual(not_allowed.status_code, 405)
        self.assertIn(b'NOT ALLOWED', not_allowed.content)

        explicit_not_allowed = api.json_view(lambda r: HttpResponseNotAllowed(['GET']))(req)
        self.assertEqual(explicit_not_allowed.status_code, 405)

    def test_whoami_endpoint(self):
        response = self.client.get('/api/whoami')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], api.JSON_CONTENT_TYPE)
        self.assertIsInstance(response.json(), dict)

        post_response = self.client.post('/api/whoami')
        self.assertEqual(post_response.status_code, 405)
        self.assertEqual(post_response.json()['errors'][0]['code'], 'NOT ALLOWED')


class APICORSMiddlewareTests(TestCase):
    @override_settings(CORS_ALLOW_ALL_ORIGINS=True, CORS_ALLOWED_ORIGINS=[])
    def test_allow_all_origins_applies_only_to_api_paths(self):
        json_response = self.client.get('/blog/index.json', HTTP_ORIGIN='https://spa.example.com')
        self.assertEqual(json_response.status_code, 200)
        self.assertEqual(json_response['Access-Control-Allow-Origin'], '*')

        whoami_response = self.client.get('/api/whoami', HTTP_ORIGIN='https://spa.example.com')
        self.assertEqual(whoami_response.status_code, 200)
        self.assertEqual(whoami_response['Access-Control-Allow-Origin'], '*')

        html_response = self.client.get('/blog/', HTTP_ORIGIN='https://spa.example.com')
        self.assertEqual(html_response.status_code, 200)
        self.assertNotIn('Access-Control-Allow-Origin', html_response)

    @override_settings(
        CORS_ALLOW_ALL_ORIGINS=False,
        CORS_ALLOWED_ORIGINS=['https://spa.example.com/'],
    )
    def test_allowed_origins_sets_origin_and_vary(self):
        allowed = self.client.get('/blog/index.json', HTTP_ORIGIN='https://spa.example.com')
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed['Access-Control-Allow-Origin'], 'https://spa.example.com')
        self.assertIn('Origin', allowed['Vary'])

        disallowed = self.client.get('/blog/index.json', HTTP_ORIGIN='https://evil.example.com')
        self.assertEqual(disallowed.status_code, 200)
        self.assertNotIn('Access-Control-Allow-Origin', disallowed)
        self.assertIn('Origin', disallowed['Vary'])

        no_origin = self.client.get('/blog/index.json')
        self.assertEqual(no_origin.status_code, 200)
        self.assertNotIn('Access-Control-Allow-Origin', no_origin)
        self.assertIn('Origin', no_origin['Vary'])

    @override_settings(
        CORS_ALLOW_ALL_ORIGINS=False,
        CORS_ALLOWED_ORIGINS=['https://spa.example.com'],
    )
    def test_preflight_options_requests(self):
        preflight = self.client.options(
            '/blog/index.json',
            HTTP_ORIGIN='https://spa.example.com',
            HTTP_ACCESS_CONTROL_REQUEST_METHOD='GET',
        )
        self.assertEqual(preflight.status_code, 204)
        self.assertEqual(preflight['Access-Control-Allow-Origin'], 'https://spa.example.com')
        self.assertEqual(preflight['Access-Control-Allow-Methods'], 'GET, HEAD, OPTIONS')
        self.assertIn('Content-Type', preflight['Access-Control-Allow-Headers'])
        self.assertIn('Origin', preflight['Vary'])

        disallowed_preflight = self.client.options(
            '/gallery/index.json',
            HTTP_ORIGIN='https://evil.example.com',
            HTTP_ACCESS_CONTROL_REQUEST_METHOD='GET',
        )
        self.assertEqual(disallowed_preflight.status_code, 204)
        self.assertNotIn('Access-Control-Allow-Origin', disallowed_preflight)

    @override_settings(CORS_ALLOW_ALL_ORIGINS=False, CORS_ALLOWED_ORIGINS=[])
    def test_cors_disabled_when_no_origins_configured(self):
        response = self.client.get('/blog/index.json', HTTP_ORIGIN='https://spa.example.com')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('Access-Control-Allow-Origin', response)
        self.assertNotIn('Vary', response)
