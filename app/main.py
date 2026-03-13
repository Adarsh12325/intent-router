# app/main.py

from .router import route_and_respond


def main():
    print("Intent Router CLI (type 'quit' to exit)")
    while True:
        user_message = input("\nYou: ")
        if user_message.strip().lower() in {"quit", "exit"}:
            break
        reply = route_and_respond(user_message)
        print(f"\nAssistant: {reply}")


if __name__ == "__main__":
    main()
