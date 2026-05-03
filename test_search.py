import asyncio
from backend.retrieval.web_search import perform_web_search

async def test():
    print("Testing 'Dune Part 2 plot'...")
    res = await perform_web_search("Dune Part 2 plot")
    print("Results:", res)

if __name__ == "__main__":
    asyncio.run(test())
