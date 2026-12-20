"""API integration tests: auth, projects, generation with the template engine,
scene editing, backup/restore and preview."""

PROJECT = {
    "title": "Our Story",
    "description": "A test project",
    "story_type": "romance",
    "style": "dreamy",
    "aspect": "16:9",
    "fps": 24,
}


def _create_project(client, headers):
    res = client.post("/api/v1/projects", json=PROJECT, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()


def test_auth_me_and_unauthorized(client, user_token):
    headers, user = user_token
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["email"] == user["email"]
    assert client.get("/api/v1/projects").status_code == 401


def test_project_generation_end_to_end(client, user_token):
    headers, _ = user_token
    project = _create_project(client, headers)
    assert project["width"] == 1920 and project["height"] == 1080

    res = client.post(
        f"/api/v1/projects/{project['id']}/generate",
        json={"brief": "A beautiful animated story about the day we met at a coffee shop.", "duration": 30},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["engine"] == "template"
    assert len(body["plan"]["scenes"]) >= 4

    scenes = client.get(f"/api/v1/projects/{project['id']}/scenes", headers=headers).json()
    assert len(scenes) >= 4
    first = scenes[0]
    assert first["document"]["layers"], "scene has layers"
    assert first["animation"]["tracks"], "scene has animation tracks"

    preview = client.get(
        f"/api/v1/projects/{project['id']}/preview",
        params={"scene_id": first["id"], "t": 1.0},
        headers=headers,
    )
    assert preview.status_code == 200
    assert preview.headers["content-type"].startswith("image/svg+xml")
    assert preview.text.startswith("<svg")


def test_scene_editing_flow(client, user_token):
    headers, _ = user_token
    project = _create_project(client, headers)
    client.post(
        f"/api/v1/projects/{project['id']}/generate",
        json={"brief": "A tiny story about a cat and a dog.", "duration": 12},
        headers=headers,
    )
    scenes = client.get(f"/api/v1/projects/{project['id']}/scenes", headers=headers).json()
    scene = scenes[0]
    res = client.patch(f"/api/v1/scenes/{scene['id']}", json={"title": "New title", "duration": 4.5}, headers=headers)
    assert res.status_code == 200 and res.json()["title"] == "New title"

    dup = client.post(f"/api/v1/scenes/{scene['id']}/duplicate", headers=headers)
    assert dup.status_code == 200 and dup.json()["id"] != scene["id"]

    split = client.post(f"/api/v1/scenes/{scene['id']}/split", json={"at_time": 2.0}, headers=headers)
    assert split.status_code == 200 and len(split.json()) == 2

    order = [s["id"] for s in client.get(f"/api/v1/projects/{project['id']}/scenes", headers=headers).json()]
    reordered = list(reversed(order))
    res = client.put(f"/api/v1/scenes/by-project/{project['id']}/reorder", json={"scene_ids": reordered}, headers=headers)
    assert res.status_code == 200
    assert [s["id"] for s in res.json()] == reordered

    deleted = client.delete(f"/api/v1/scenes/{scene['id']}", headers=headers)
    assert deleted.status_code == 204


def test_project_bundle_roundtrip(client, user_token):
    headers, _ = user_token
    project = _create_project(client, headers)
    client.post(
        f"/api/v1/projects/{project['id']}/generate",
        json={"brief": "A nostalgic story about grandma's kitchen.", "duration": 15},
        headers=headers,
    )
    bundle = client.get(f"/api/v1/projects/{project['id']}/bundle", headers=headers).json()
    assert bundle["format"] == "svg-studio-project/1"
    restored = client.post("/api/v1/projects/restore", json=bundle, headers=headers)
    assert restored.status_code == 200, restored.text
    restored_id = restored.json()["id"]
    scenes = client.get(f"/api/v1/projects/{restored_id}/scenes", headers=headers).json()
    assert len(scenes) == len(bundle["scenes"])


def test_project_duplicate_and_delete(client, user_token):
    headers, _ = user_token
    project = _create_project(client, headers)
    dup = client.post(f"/api/v1/projects/{project['id']}/duplicate", headers=headers)
    assert dup.status_code == 200 and dup.json()["id"] != project["id"]
    assert client.delete(f"/api/v1/projects/{project['id']}", headers=headers).status_code == 204
    assert client.get(f"/api/v1/projects/{project['id']}", headers=headers).status_code == 404


def test_memories_to_scenes(client, user_token):
    headers, _ = user_token
    m1 = client.post("/api/v1/memories", json={"title": "First trip", "text": "We drove to the coast.", "mood": "love"}, headers=headers)
    assert m1.status_code == 201
    res = client.post("/api/v1/memories/to-scenes", json={"memory_ids": [m1.json()["id"]], "style": "nostalgic"}, headers=headers)
    assert res.status_code == 200, res.text
    assert res.json()["engine"] == "template"


def test_characters_crud_and_svg(client, user_token):
    headers, _ = user_token
    res = client.post("/api/v1/characters", json={"name": "Maya", "role": "hero"}, headers=headers)
    assert res.status_code == 201, res.text
    char = res.json()
    assert char["poses"]["standing"].startswith("<g")
    svg = client.get(f"/api/v1/characters/{char['id']}/svg", params={"pose": "waving"}, headers=headers)
    assert svg.status_code == 200 and svg.text.startswith("<svg")
    updated = client.patch(f"/api/v1/characters/{char['id']}", json={"appearance": {"hair_style": "long"}}, headers=headers)
    assert updated.status_code == 200


def test_api_keys_and_settings(client, user_token):
    headers, _ = user_token
    key = client.post("/api/v1/api-keys", json={"name": "dev", "scopes": ["read"]}, headers=headers)
    assert key.status_code == 201
    full = key.json()["key"]
    assert full.startswith("svg_")
    # The API key authenticates like a bearer token.
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {full}"})
    assert res.status_code == 200
    setting = client.put("/api/v1/settings", json={"key": "editor", "value": {"zoom": 2}}, headers=headers)
    assert setting.status_code == 200
    assert client.get("/api/v1/settings", headers=headers).json()[0]["key"] == "editor"
    assert client.delete(f"/api/v1/api-keys/{key.json()['id']}", headers=headers).status_code == 204


def test_api_key_scopes_are_enforced(client, user_token):
    headers, _ = user_token
    read_key = client.post("/api/v1/api-keys", json={"name": "read-only", "scopes": ["read"]}, headers=headers).json()
    write_key = client.post("/api/v1/api-keys", json={"name": "writer", "scopes": ["write"]}, headers=headers).json()
    assert client.get("/api/v1/projects", headers={"Authorization": f"Bearer {read_key['key']}"}).status_code == 200
    denied = client.post("/api/v1/projects", json={"title": "Nope"}, headers={"Authorization": f"Bearer {read_key['key']}"})
    assert denied.status_code == 403
    created = client.post("/api/v1/projects", json={"title": "Via API key"}, headers={"X-API-Key": write_key["key"]})
    assert created.status_code == 201


def test_template_catalog(client):
    scenes = client.get("/api/v1/templates/scenes").json()
    assert len(scenes) >= 19
    assert client.get("/api/v1/templates/styles").json()["dreamy"]["accent"].startswith("#")
