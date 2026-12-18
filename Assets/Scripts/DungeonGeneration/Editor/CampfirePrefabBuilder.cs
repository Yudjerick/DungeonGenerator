using System.IO;
using UnityEditor;
using UnityEngine;

namespace DungeonGeneration.EditorTools
{
    /// <summary>
    /// Builds CampfireLarge: the fire pit model from campfire.fbx, an enlarged fire made of the existing
    /// Campfire VFX and one bright point light. Runs once automatically when the prefab is missing;
    /// rebuild with Tools/Dungeon/Build Campfire Prefab.
    /// </summary>
    public class CampfirePrefabBuilder : AssetPostprocessor
    {
        public const string PrefabPath = "Assets/Prefabs/Enviroment/CampfireLarge.prefab";
        private const string ModelPath = "Assets/Graphics/3D/Fortress/Enviroment/Campfire/campfire.fbx";
        private const string FireVfxPath = "Assets/Prefabs/VFX/Campfire.prefab";

        // (position, scale) of the flame effects: one big flame over the logs and two smaller tongues
        private static readonly (Vector3 position, float scale)[] Flames =
        {
            (new Vector3(0f, 0.12f, 0f), 2.4f),
            (new Vector3(0.16f, 0.08f, 0.1f), 1.5f),
            (new Vector3(-0.14f, 0.08f, -0.12f), 1.5f),
        };

        private static void OnPostprocessAllAssets(string[] imported, string[] deleted, string[] moved, string[] movedFrom)
        {
            if (File.Exists(PrefabPath) || AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath) == null)
            {
                return;
            }
            EditorApplication.delayCall += () =>
            {
                if (!File.Exists(PrefabPath))
                {
                    Build();
                }
            };
        }

        [MenuItem("Tools/Dungeon/Build Campfire Prefab")]
        public static void Build()
        {
            var root = new GameObject("CampfireLarge");
            try
            {
                var model = RoomPrefabBuildUtility.AddModel(ModelPath, root.transform);
                if (model == null)
                {
                    return;
                }
                foreach (var t in model.GetComponentsInChildren<Transform>(true))
                {
                    GameObjectUtility.SetStaticEditorFlags(t.gameObject, (StaticEditorFlags)int.MaxValue);
                }

                // the existing fire effect simulates in local space, so scaling the instance makes the flames bigger
                int flameIndex = 0;
                foreach (var (position, scale) in Flames)
                {
                    var flame = RoomPrefabBuildUtility.AddPrefab(FireVfxPath, root.transform, $"Flame{flameIndex++}", position, 0);
                    if (flame == null)
                    {
                        continue;
                    }
                    flame.transform.localScale = Vector3.one * scale;
                    // one shared light below instead of a weak light per effect
                    foreach (var light in flame.GetComponentsInChildren<Light>(true))
                    {
                        light.enabled = false;
                    }
                }

                var fireLight = new GameObject("Fire Light").AddComponent<Light>();
                fireLight.transform.SetParent(root.transform, false);
                fireLight.transform.localPosition = new Vector3(0, 0.9f, 0);
                fireLight.type = LightType.Point;
                fireLight.color = new Color(1f, 0.62f, 0.28f);
                fireLight.intensity = 4f;            // wall torches: 1.12
                fireLight.range = 11f;               // wall torches: 2.84
                fireLight.shadows = LightShadows.Soft;

                // keeps players and enemies out of the fire; the model itself has no mesh collider
                var blocker = root.AddComponent<BoxCollider>();
                blocker.center = new Vector3(0, 0.25f, 0);
                blocker.size = new Vector3(1.45f, 0.5f, 1.45f);

                PrefabUtility.SaveAsPrefabAsset(root, PrefabPath, out bool success);
                Debug.Log($"[RoomPrefabBuild] {(success ? "Saved" : "FAILED to save")} {PrefabPath}; flames: {flameIndex}");
            }
            finally
            {
                Object.DestroyImmediate(root);
            }
        }
    }
}
