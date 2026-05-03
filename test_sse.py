import requests

try:
    with open('requirements.txt', 'rb') as f:
        files = {'file': ('test.txt', f)}
        response = requests.post('http://127.0.0.1:8000/api/upload', files=files, params={'strategy':'fixed'}, stream=True)
        
        with open('debug_sse.txt', 'wb') as out:
            out.write(f"Status: {response.status_code}\n".encode())
            out.write(f"Headers: {dict(response.headers)}\n\n".encode())
            for chunk in response.iter_content(chunk_size=None):
                out.write(chunk)
    print("Done!")
except Exception as e:
    with open('debug_sse.txt', 'w') as out:
        out.write(f"Error: {e}")
    print(f"Error: {e}")
