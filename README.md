# SIC application template

Start your own project with the [Social Interaction Cloud (SIC)](https://social-ai-vu.github.io/social-interaction-cloud/).
This small application shows the camera of your computer. It needs no robot and no keys.

Choose **Use this template** on GitHub to make your own repository, and clone it.

## 1. Install

You need Python 3.10 to 3.14. We recommend 3.12, because all extras of SIC support it.

**Windows** (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy conf\.example_env conf\.env
```

If Windows does not allow the second line, run this first: `Set-ExecutionPolicy -Scope Process RemoteSigned`

**macOS**

```bash
brew install redis
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp conf/.example_env conf/.env
```

**Ubuntu and Debian**

```bash
sudo apt install redis-server libportaudio2 python3-venv
sudo systemctl disable --now redis-server   # we start Redis ourselves
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp conf/.example_env conf/.env
```

## 2. Run

Start Redis in one terminal, from the main folder, and keep it open:

| System | Command |
| --- | --- |
| Windows | `conf\redis\redis-server.exe conf/redis/redis.conf` |
| macOS, Linux | `redis-server conf/redis/redis.conf` |

Start the application in a second terminal, with the environment activated:

```bash
python app.py
```

A window shows your camera. Press `q` in that window to stop.

## 3. Make it your own

| File | What it is for |
| --- | --- |
| `app.py` | Your application. Add devices and services in `setup()`, and what it does in `run()` |
| `requirements.txt` | The packages you need |
| `conf/.env` | Your settings and keys. Git ignores this file |
| `conf/google/` | Your Google key file, if you use a Google service. Git ignores it too |
| `conf/redis/` | The settings of Redis, and Redis itself for Windows |
| `tests/` | A check that the application starts |

**Use a service**, such as an LLM. Add its packages to `requirements.txt`, for example
`social-interaction-cloud[llm]>=2.6.1`. Put your key in `conf/.env`. Then start the service in its own terminal,
for example with `run-llm`. See [how to use a service](https://social-ai-vu.github.io/social-interaction-cloud/api/how_to_use_a_service.html).

**Use a robot.** The robot must be able to reach Redis on your computer:

1. Choose a password. Put it in `conf/redis/redis.conf` and in `conf/.env`.
2. Change `bind 127.0.0.1` to `bind 0.0.0.0` in `conf/redis/redis.conf`, and start Redis again.
3. Follow [the page of your robot](https://social-ai-vu.github.io/social-interaction-cloud/getting_started.html).

**More examples** are in [sic-demos](https://github.com/Social-AI-VU/sic-demos).

## Check your application

This starts the application with a fake camera. It needs no camera and no running Redis. GitHub does the same after every push.

```bash
python -m unittest discover tests -v
```

The check expects the camera images. Change `tests/` when your application does something else.

## License

This template has the [Apache License 2.0](LICENSE). Choose your own license for your project, and keep the [NOTICE](NOTICE) file.
Redis for Windows has [its own licenses](conf/redis/README.md).

## Problems

| What you see | What to do |
| --- | --- |
| Nothing for up to a minute, then `TLS required` or `Connection refused` | Redis is not running. Start it, see step 2 |
| `Address already in use` | Redis already runs on this computer. Stop the other one |
| `AuthenticationError: HELLO must be called ...` | Use the same password in `conf/.env` and `conf/redis/redis.conf` |
| No window with your camera | Close other programs that use the camera, and allow access to it in your system settings |

More help is in the [FAQ of SIC](https://social-ai-vu.github.io/social-interaction-cloud/faq.html).
