import os
import sys
import types
import unittest

APP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'app'))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)


class _FakePart:
    @staticmethod
    def from_text(text):
        return {'text': text}

    @staticmethod
    def from_bytes(data, mime_type):
        return {'inline_data': {'mime_type': mime_type, 'data': data}}


class _HarmCategoryCollection:
    members = [types.SimpleNamespace(value='HARM_CATEGORY_HARASSMENT')]

    def __iter__(self):
        return iter(self.members)


class _FakeTypes:
    Part = _FakePart
    HarmCategory = _HarmCategoryCollection()

    @staticmethod
    def SafetySetting(category=None, threshold=None):
        return {'category': category, 'threshold': threshold}

    @staticmethod
    def GenerateContentConfig(**kwargs):
        return kwargs


class _FakeModels:
    def __init__(self):
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        return types.SimpleNamespace(text='{"steps": [], "done": "ok"}')


class _FakeClient:
    def __init__(self, api_key=None):
        self.api_key = api_key
        self.models = _FakeModels()


class _FakeScreen:
    SCREENSHOT_BASE64 = 'iVBORw0KGgoAAAANSUhEUg=='

    def get_screenshot_in_base64(self):
        return self.SCREENSHOT_BASE64


def _install_stubs():
    fake_google = types.ModuleType('google')
    fake_google.__path__ = []
    fake_genai = types.ModuleType('google.genai')
    fake_genai.__path__ = []
    fake_genai.Client = _FakeClient
    fake_genai.types = _FakeTypes
    fake_google.genai = fake_genai

    fake_utils = types.ModuleType('utils')
    fake_utils.__path__ = []
    fake_screen = types.ModuleType('utils.screen')
    fake_screen.Screen = _FakeScreen
    fake_utils.screen = fake_screen

    sys.modules['google'] = fake_google
    sys.modules['google.genai'] = fake_genai
    sys.modules['utils'] = fake_utils
    sys.modules['utils.screen'] = fake_screen
    sys.modules.pop('models.gemini', None)


_install_stubs()
from models.gemini import Gemini  # noqa: E402


class TestGeminiScreenshotMimeType(unittest.TestCase):
    def setUp(self):
        self.gemini = Gemini('gemini-2.0-flash', 'test-key', 'system context')

    def test_format_user_request_declares_png_for_screenshot(self):
        content = self.gemini.format_user_request_for_llm('open notepad', 0)
        inline_parts = [p['inline_data'] for p in content if 'inline_data' in p]
        self.assertEqual(len(inline_parts), 1)
        # app/utils/screen.py encodes screenshots as PNG, so the declared MIME
        # must be image/png or Gemini rejects the image with 400 INVALID_ARGUMENT.
        self.assertEqual(inline_parts[0]['mime_type'], 'image/png')
        self.assertEqual(inline_parts[0]['data'], _FakeScreen.SCREENSHOT_BASE64)

    def test_get_instructions_sends_png_screenshot_to_gemini(self):
        result = self.gemini.get_instructions_for_objective('open notepad', 0)
        self.assertEqual(result, {'steps': [], 'done': 'ok'})
        call = self.gemini.client.models.calls[-1]
        self.assertIn('config', call)
        inline_parts = [p['inline_data'] for p in call['contents'] if 'inline_data' in p]
        self.assertEqual(len(inline_parts), 1)
        self.assertEqual(inline_parts[0]['mime_type'], 'image/png')


if __name__ == '__main__':
    unittest.main()
