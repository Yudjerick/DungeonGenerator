using System.IO;
using UnityEditor;
using UnityEngine;

namespace DungeonGeneration.EditorTools
{
    /// <summary>
    /// Builds the collapsed corridor dead ends (one prefab per open direction) from corridor_collapsed.fbx and
    /// puts them into the single-direction entries of FortressPack, where unused doorways were closed by MockCube.
    /// Runs once automatically when the prefabs are missing; rebuild with Tools/Dungeon/Build Collapsed Corridor Prefabs.
    /// </summary>
    public class CollapsedCorridorPrefabBuilder : AssetPostprocessor
    {
        private const string ModelPath = "Assets/Graphics/3D/Fortress/Corridors/Collapsed/corridor_collapsed.fbx";
        private const string Folder = "Assets/Prefabs/Corridors/Fortress/Collapsed";
        private const string PackPath = "Assets/Graphics/FortressPack.asset";

        // The model is open towards +z; the open side must face the room, i.e. the unused door's forward.
        private static readonly (CorridorDirection direction, string name, float yaw)[] Variants =
        {
            (CorridorDirection.Forward, "Collapsed_F", 0),
            (CorridorDirection.Right, "Collapsed_R", 90),
            (CorridorDirection.Back, "Collapsed_B", 180),
            (CorridorDirection.Left, "Collapsed_L", -90),
        };

        private static string PrefabPath(string name) => $"{Folder}/{name}.prefab";

        private static void OnPostprocessAllAssets(string[] imported, string[] deleted, string[] moved, string[] movedFrom)
        {
            if (File.Exists(PrefabPath(Variants[0].name)) || AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath) == null)
            {
                return;
            }
            EditorApplication.delayCall += () =>
            {
                if (!File.Exists(PrefabPath(Variants[0].name)))
                {
                    Build();
                }
            };
        }

        [MenuItem("Tools/Dungeon/Build Collapsed Corridor Prefabs")]
        public static void Build()
        {
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
            if (model == null)
            {
                Debug.LogError($"[CollapsedCorridor] Model not found at {ModelPath}");
                return;
            }
            var pack = AssetDatabase.LoadAssetAtPath<CorridorSegmentPack>(PackPath);
            var packObject = pack == null ? null : new SerializedObject(pack);
            var segments = packObject?.FindProperty("corridorSegments");

            foreach (var (direction, name, yaw) in Variants)
            {
                var root = new GameObject(name);
                try
                {
                    // the generator instantiates segments with identity rotation, so the turn lives on a child
                    var pivot = new GameObject("Pivot").transform;
                    pivot.SetParent(root.transform, false);
                    pivot.localRotation = Quaternion.Euler(0, yaw, 0);
                    var instance = (GameObject)PrefabUtility.InstantiatePrefab(model);
                    instance.transform.SetParent(pivot, false);
                    foreach (var t in root.GetComponentsInChildren<Transform>(true))
                    {
                        GameObjectUtility.SetStaticEditorFlags(t.gameObject, (StaticEditorFlags)int.MaxValue);
                    }
                    if (!AssetDatabase.IsValidFolder(Folder))
                    {
                        AssetDatabase.CreateFolder(Path.GetDirectoryName(Folder).Replace('\\', '/'), Path.GetFileName(Folder));
                    }
                    var saved = PrefabUtility.SaveAsPrefabAsset(root, PrefabPath(name), out bool success);
                    var bounds = instance.GetComponentInChildren<MeshRenderer>().bounds;
                    Debug.Log($"[CollapsedCorridor] {(success ? "Saved" : "FAILED to save")} {PrefabPath(name)}; bounds min {bounds.min} max {bounds.max}");
                    if (success && segments != null)
                    {
                        AssignToPack(segments, direction, saved);
                    }
                }
                finally
                {
                    Object.DestroyImmediate(root);
                }
            }

            if (packObject != null)
            {
                packObject.ApplyModifiedPropertiesWithoutUndo();
                AssetDatabase.SaveAssets();
            }
            else
            {
                Debug.LogWarning($"[CollapsedCorridor] {PackPath} not found, assign the prefabs to the segment pack manually");
            }
        }

        /// <summary>Replaces the variants of the pack entry whose only direction is <paramref name="direction"/>.</summary>
        private static void AssignToPack(SerializedProperty segments, CorridorDirection direction, GameObject prefab)
        {
            for (int i = 0; i < segments.arraySize; i++)
            {
                var entry = segments.GetArrayElementAtIndex(i);
                var directions = entry.FindPropertyRelative("directions");
                if (directions.arraySize != 1 || directions.GetArrayElementAtIndex(0).enumValueIndex != (int)direction)
                {
                    continue;
                }
                var variants = entry.FindPropertyRelative("variants");
                variants.arraySize = 1;
                var variant = variants.GetArrayElementAtIndex(0);
                variant.FindPropertyRelative("segmentObject").objectReferenceValue = prefab;
                variant.FindPropertyRelative("weight").floatValue = 1f;
                Debug.Log($"[CollapsedCorridor] FortressPack: {direction} -> {prefab.name}");
                return;
            }
            Debug.LogWarning($"[CollapsedCorridor] FortressPack has no single-direction entry for {direction}");
        }
    }
}
