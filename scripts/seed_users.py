from __future__ import annotations

from db.repo import Repo

def main() -> None:
    repo = Repo()
    # Known demo credentials:
    repo.upsert_user("sharan", "pass123")
    repo.upsert_user("janisha", "pass123")
    repo.upsert_user("ra", "admin123")
    print("Seeded users:")
    print("  sharan / pass123")
    print("  janisha / pass123")
    print("  ra / admin123")

if __name__ == "__main__":
    main()
