import sys
import traceback

def test_app():
    try:
        print("Importing main module...")
        import backend.main
        print("Successfully imported backend.main!")
    except BaseException as e:
        print(f"FAILED TO IMPORT: {type(e).__name__}: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    test_app()
