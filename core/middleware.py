import time


class RequestLoggingMiddleware:
    """
    Custom Django middleware that logs HTTP method, endpoint path,
    response status code, and execution time in milliseconds for every request.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start_time = time.perf_counter()
        status_code = 500
        try:
            response = self.get_response(request)
            status_code = response.status_code
            return response
        finally:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            print(
                f'[REQUEST] {request.method} {request.path} '
                f'| STATUS: {status_code} | TIME: {elapsed_ms:.2f} ms'
            )
