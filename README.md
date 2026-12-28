# SIC demos

Examples for the [Social Interaction Cloud (SIC)](https://social-ai-vu.github.io/social-interaction-cloud/).
Each demo shows one device or service, such as the camera of a NAO or a conversation with an LLM.

This repository was called `sic_applications` before. The old address still works.

## Run a demo

1. Install SIC, and get Redis. See the [installation page](https://social-ai-vu.github.io/social-interaction-cloud/tutorials/1_installation.html).
   Redis for Windows is in `conf/redis`.
2. Copy `conf/.example_env` to `conf/.env`. Add your keys there. Git ignores this file.
3. Start Redis in its own terminal, from the main folder:
   - Windows: `conf\redis\redis-server.exe conf/redis/redis.conf`
   - macOS and Linux: `redis-server conf/redis/redis.conf`
4. Read the explanation in the file of the demo. It says which services to start.
5. Run it from its own folder, for example:

```bash
cd demos/desktop
python demo_desktop_camera.py
```

**Safety:** Redis accepts connections from the whole network, because robots need it. The default password is public,
and the demos do not work with another password yet. Only run them on a network that you trust.

## Folders

| Folder | What is in it |
| --- | --- |
| `demos/desktop` | Demos for the camera, microphone and speakers of your computer, and for most services |
| `demos/nao`, `pepper`, `alphamini`, `reachy_mini`, `franka` | Demos per robot |
| `demos/nardial` | Conversations with [NarDial](https://github.com/Social-AI-VU/nardial) |
| `demos/webserver`, `datastore`, `mcp` | Web pages, stored data, and robots that an LLM controls |
| `custom_components` | How to make your own component |

## License

The demos have the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for included work of others.
Some demos use software with another license. NarDial up to and including 0.5.2 and Ultralytics (object detection) have
the AGPL-3.0 license. Check what that means before you share an application that uses them.

## For developers

This repository is linked to `sic-app-template`, where new projects start. `app.py`, `requirements.txt`, `tests/` and
`conf/` come from there. Change them in the template first. Then merge the template here:

```bash
git remote add template https://github.com/Social-AI-VU/sic-app-template.git   # only once
git fetch template
git merge template/main
```

Keep our own version of `README.md` and `NOTICE`, and of the `bind` line in `conf/redis/redis.conf`.
