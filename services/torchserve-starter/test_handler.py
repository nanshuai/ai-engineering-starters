import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from setup_handler import SetupHandler
from src.inference import Predictor, parse


class HandlerTest(unittest.TestCase):
    def test_dynamic_batch(self):
        service = SetupHandler()
        service.config = {"max_rows": 4, "features": 2}
        service.model = Mock(text=False)
        service.model.run.return_value = ([2, 4, 6], "off")
        context = SimpleNamespace(
            metrics=None, request_processor=True, set_response_status=Mock(), get_request_id=str
        )
        result = service.handle(
            [
                {"body": {"instances": [[0, 1], [0, 2]]}},
                {"body": {}},
                {"data": b'{"instances":[[0,3]]}'},
            ],
            context,
        )
        service.model.run.assert_called_once_with([[0, 1], [0, 2], [0, 3]])
        context.set_response_status.assert_called_once_with(400, "Bad Request", idx=1)
        self.assertEqual([x.get("predictions") for x in result], [[2, 4], None, [6]])

    def test_input_validation(self):
        for row in ([True, 1], [1, float("nan")], [], [1, 2, 3]):
            self.assertRaises(
                ValueError, parse, {"body": {"instances": [row]}}, {"max_rows": 4, "features": 2}
            )

    def test_redis_failure(self):
        model = Predictor.__new__(Predictor)
        model.prefix = "test:"
        model.cache_error = ConnectionError
        model.cache = Mock()
        model.cache.get.side_effect = ConnectionError
        model.predict = Mock(return_value=[2])
        self.assertEqual(model.run([[0, 1]]), ([2], "unavailable"))
        model.predict.return_value = []
        self.assertRaises(ValueError, model.run, [[0, 1]])
