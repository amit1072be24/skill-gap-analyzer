from app import create_app

app = create_app()

if __name__ == "__main__":
    # debug=True auto-reloads while developing. Turn it off before deploying.
    app.run(debug=True)