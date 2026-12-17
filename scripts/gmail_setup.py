"""Run locally with the Google OAuth Desktop client JSON. Never commit the output."""

from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow

ACCOUNT = "toprake363@gmail.com"


def main():
    path = Path(
        input("Google OAuth masaüstü JSON dosyasının yolu: ").strip()
    ).expanduser()
    flow = InstalledAppFlow.from_client_secrets_file(
        str(path),
        scopes=["https://www.googleapis.com/auth/gmail.send"],
        autogenerate_code_verifier=True,
    )
    if flow.client_type != "installed":
        raise SystemExit("Masaüstü uygulaması için OAuth istemcisi gerekiyor.")
    credentials = flow.run_local_server(
        host="127.0.0.1",
        port=0,
        login_hint=ACCOUNT,
        prompt="consent",
        access_type="offline",
        authorization_prompt_message=None,
        success_message="Yetkilendirme alındı. Bu sekmeyi kapatabilirsiniz.",
    )
    if not credentials.refresh_token:
        raise SystemExit("Yenileme anahtarı alınamadı.")
    target = Path.home() / ".toprak-gmail.env"
    import os

    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as env:
        env.write(f"GMAIL_CLIENT_ID={credentials.client_id}\n")
        env.write(f"GMAIL_CLIENT_SECRET={credentials.client_secret}\n")
        env.write(f"GMAIL_REFRESH_TOKEN={credentials.refresh_token}\n")
    print(
        f"{target} oluşturuldu. Sadece Render ortam değişkenlerine aktarın. Sohbette paylaşmayın."
    )


if __name__ == "__main__":
    main()
