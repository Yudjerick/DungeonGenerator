using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace DungeonGeneration.EditorTools
{
    /// <summary>
    /// Shared steps of the editor scripts that assemble room prefabs from imported models.
    /// </summary>
    public static class RoomPrefabBuildUtility
    {
        public const string LanternPath = "Assets/Prefabs/Enviroment/LanternCeiling.prefab";
        public const string TorchPath = "Assets/Prefabs/Enviroment/TorchWall.prefab";

        /// <summary>Lantern mesh height above its pivot: hang the pivot this much below the ceiling.</summary>
        public const float LanternHeight = 0.83f;

        /// <summary>
        /// True when the prefab is missing or was built by an older version of its builder
        /// (the version is kept as an asset label, e.g. "build-v2"). Rebuilding overwrites the prefab in place,
        /// so its GUID and references to it are kept.
        /// </summary>
        public static bool NeedsBuild(string prefabPath, int version)
        {
            if (!File.Exists(prefabPath))
            {
                return true;
            }
            var asset = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath);
            return asset != null && System.Array.IndexOf(AssetDatabase.GetLabels(asset), VersionLabel(version)) < 0;
        }

        private static string VersionLabel(int version) => $"build-v{version}";

        public static RoomData CreateRoom(string name, int width, int depth, out GameObject root)
        {
            root = new GameObject(name);
            var room = root.AddComponent<RoomData>();
            room.Width = width;
            room.Height = 1;
            room.Depth = depth;
            room.RandomRotation = true;
            room.AssociatedRooms = new List<ExtraRoomSpawningRequest>();
            room.AvailableDoors = new List<DoorData>();
            return room;
        }

        public static GameObject AddModel(string modelPath, Transform parent)
        {
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(modelPath);
            if (model == null)
            {
                Debug.LogError($"[RoomPrefabBuild] Model not found at {modelPath}");
                return null;
            }
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(model);
            // keep the importer's -90/100 transform of the mesh node
            instance.transform.SetParent(parent, false);
            return instance;
        }

        /// <summary>Adds an invisible object with a MeshCollider made from the mesh of a model.</summary>
        public static void AddMeshCollider(string modelPath, Transform parent)
        {
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(modelPath);
            var filter = model == null ? null : model.GetComponentInChildren<MeshFilter>();
            if (filter == null)
            {
                Debug.LogError($"[RoomPrefabBuild] Collider mesh not found at {modelPath}");
                return;
            }
            var collider = new GameObject("Collider").AddComponent<MeshCollider>();
            // the importer's -90/100 transform of the mesh node
            collider.transform.SetPositionAndRotation(filter.transform.position, filter.transform.rotation);
            collider.transform.localScale = filter.transform.lossyScale;
            collider.transform.SetParent(parent, false);
            collider.sharedMesh = filter.sharedMesh;
            Debug.Log($"[RoomPrefabBuild] Collider {filter.sharedMesh.name}: bounds min {collider.bounds.min} max {collider.bounds.max}");
        }

        /// <summary>A door sits in the corridor cell next to the room, its forward pointing into the room.</summary>
        public static void AddDoor(RoomData room, string name, Vector3 position, float yaw)
        {
            var door = new GameObject(name).transform;
            door.SetParent(room.transform, false);
            door.localPosition = position;
            door.localRotation = Quaternion.Euler(0, yaw, 0);
            room.AvailableDoors.Add(new DoorData { Transform = door });
        }

        public static GameObject AddPrefab(string path, Transform parent, string name, Vector3 position, float yaw)
        {
            var asset = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (asset == null)
            {
                Debug.LogWarning($"[RoomPrefabBuild] Prefab not found at {path}, skipped");
                return null;
            }
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(asset, parent);
            instance.name = name;
            instance.transform.localPosition = position;
            instance.transform.localRotation = Quaternion.Euler(0, yaw, 0);
            return instance;
        }

        /// <summary>
        /// Wall torch on the inside of a round wall. The torch's back plate is 0.1 behind its pivot along local -x.
        /// </summary>
        public static void AddTorchOnRoundWall(Transform parent, string name, Vector2 centre, float wallRadius, float angleDeg, float y)
        {
            float a = angleDeg * Mathf.Deg2Rad;
            float r = wallRadius - 0.1f;
            var position = new Vector3(centre.x + r * Mathf.Cos(a), y, centre.y + r * Mathf.Sin(a));
            AddPrefab(TorchPath, parent, name, position, 180f - angleDeg);
        }

        /// <summary>Marks everything static, saves the prefab and logs what was built.</summary>
        public static RoomData Save(GameObject root, string prefabPath, GameObject model, int version = 1)
        {
            foreach (var t in root.GetComponentsInChildren<Transform>(true))
            {
                GameObjectUtility.SetStaticEditorFlags(t.gameObject, (StaticEditorFlags)int.MaxValue);
            }
            var folder = Path.GetDirectoryName(prefabPath).Replace('\\', '/');
            if (!AssetDatabase.IsValidFolder(folder))
            {
                AssetDatabase.CreateFolder(Path.GetDirectoryName(folder).Replace('\\', '/'), Path.GetFileName(folder));
            }
            var saved = PrefabUtility.SaveAsPrefabAsset(root, prefabPath, out bool success);
            if (success)
            {
                AssetDatabase.SetLabels(saved, new[] { VersionLabel(version) });
            }

            string details = "";
            if (model != null)
            {
                var renderer = model.GetComponentInChildren<MeshRenderer>();
                var materials = renderer == null ? "none" : string.Join(", ", System.Array.ConvertAll(renderer.sharedMaterials, m => m == null ? "null" : m.name));
                var bounds = renderer == null ? default : renderer.bounds;
                details = $"; materials: {materials}; mesh colliders: {model.GetComponentsInChildren<MeshCollider>().Length}; " +
                          $"bounds min {bounds.min} max {bounds.max}";
            }
            Debug.Log($"[RoomPrefabBuild] {(success ? "Saved" : "FAILED to save")} {prefabPath}{details}");
            return success ? saved.GetComponent<RoomData>() : null;
        }
    }
}
