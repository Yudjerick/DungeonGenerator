using System.IO;
using UnityEditor;
using UnityEngine;

namespace DungeonGeneration.EditorTools
{
    /// <summary>
    /// Builds the two-storey round tower from tower_3x3.fbx:
    /// Tower_1x3x3_Top goes into a floor's room list and spawns Tower_1x3x3_Bottom one floor lower
    /// (AssociatedRooms, FloorOffset 1). The whole mesh belongs to the top room and reaches 4 m down.
    /// Runs once automatically when the prefabs are missing; rebuild with Tools/Dungeon/Build Tower Room Prefabs.
    /// </summary>
    public class TowerRoomPrefabBuilder : AssetPostprocessor
    {
        private const string ModelPath = "Assets/Graphics/3D/Fortress/Rooms/Tower/tower_3x3.fbx";
        // same room with a ramp instead of the steps, used only for physics and NavMesh
        private const string ColliderPath = "Assets/Graphics/3D/Fortress/Rooms/Tower/tower_3x3_collider.fbx";
        private const string Folder = "Assets/Prefabs/Rooms/Fortress/Tower";
        private const string TopPath = Folder + "/Tower_1x3x3_Top.prefab";
        private const string BottomPath = Folder + "/Tower_1x3x3_Bottom.prefab";

        // Must match build_tower_room.py
        private static readonly Vector2 Centre = new Vector2(3, 3);
        private const float WallRadius = 4.25f;
        private const float DomeCrown = 2.65f;
        private const float TorchY = 0.24f;
        // v2: campfire in the middle of the lower storey
        // v3: separate collider mesh with a ramp over the stair
        private const int BuildVersion = 3;

        private static void OnPostprocessAllAssets(string[] imported, string[] deleted, string[] moved, string[] movedFrom)
        {
            if (!NeedsBuild() || AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath) == null ||
                AssetDatabase.LoadAssetAtPath<GameObject>(ColliderPath) == null)
            {
                return;
            }
            EditorApplication.delayCall += () =>
            {
                if (NeedsBuild())
                {
                    Build();
                }
            };
        }

        private static bool NeedsBuild() =>
            RoomPrefabBuildUtility.NeedsBuild(TopPath, BuildVersion) || RoomPrefabBuildUtility.NeedsBuild(BottomPath, BuildVersion);

        [MenuItem("Tools/Dungeon/Build Tower Room Prefabs")]
        public static void Build()
        {
            if (!File.Exists(CampfirePrefabBuilder.PrefabPath))
            {
                CampfirePrefabBuilder.Build();
            }
            if (!File.Exists(CampfirePrefabBuilder.PrefabPath))
            {
                // campfire.fbx is not imported yet; the next import pass runs this again
                Debug.LogWarning("[RoomPrefabBuild] Tower rebuild postponed: CampfireLarge prefab is not ready");
                return;
            }
            var bottom = BuildBottom();
            if (bottom != null)
            {
                BuildTop(bottom);
            }
        }

        /// <summary>Lower storey: three doors (south, east, west under the landing), two torches and a campfire.</summary>
        private static RoomData BuildBottom()
        {
            var room = RoomPrefabBuildUtility.CreateRoom("Tower_1x3x3_Bottom", 3, 3, out var root);
            try
            {
                RoomPrefabBuildUtility.AddDoor(room, "Door_South", new Vector3(3, 0, -3), 0);
                RoomPrefabBuildUtility.AddDoor(room, "Door_East", new Vector3(9, 0, 3), -90);
                RoomPrefabBuildUtility.AddDoor(room, "Door_West", new Vector3(-3, 0, 3), 90);
                // wall segments free of doors and of the stair
                RoomPrefabBuildUtility.AddTorchOnRoundWall(root.transform, "TorchWall_SW", Centre, WallRadius, 225, TorchY);
                RoomPrefabBuildUtility.AddTorchOnRoundWall(root.transform, "TorchWall_SE", Centre, WallRadius, 315, TorchY);
                // fire pit on the flagstone disc in the middle of the floor (floor is 1.2 below the pivot)
                RoomPrefabBuildUtility.AddPrefab(CampfirePrefabBuilder.PrefabPath, root.transform, "CampfireLarge", new Vector3(Centre.x, -1.2f, Centre.y), 0);
                return RoomPrefabBuildUtility.Save(root, BottomPath, null, BuildVersion);
            }
            finally
            {
                Object.DestroyImmediate(root);
            }
        }

        /// <summary>Upper storey: the tower mesh, one door onto the landing, lantern under the dome.</summary>
        private static void BuildTop(RoomData bottom)
        {
            var room = RoomPrefabBuildUtility.CreateRoom("Tower_1x3x3_Top", 3, 3, out var root);
            try
            {
                var model = RoomPrefabBuildUtility.AddModel(ModelPath, root.transform);
                RoomPrefabBuildUtility.AddMeshCollider(ColliderPath, root.transform);
                RoomPrefabBuildUtility.AddDoor(room, "Door_West", new Vector3(-3, 0, 3), 90);
                room.AssociatedRooms.Add(new ExtraRoomSpawningRequest { ExtraRoom = bottom, FloorOffset = 1 });

                RoomPrefabBuildUtility.AddPrefab(RoomPrefabBuildUtility.LanternPath, root.transform, "LanternCeiling",
                    new Vector3(Centre.x, DomeCrown - RoomPrefabBuildUtility.LanternHeight, Centre.y), 0);
                // above the upper part of the stair
                RoomPrefabBuildUtility.AddTorchOnRoundWall(root.transform, "TorchWall_Stair", Centre, WallRadius, 125, TorchY);
                RoomPrefabBuildUtility.Save(root, TopPath, model, BuildVersion);
            }
            finally
            {
                Object.DestroyImmediate(root);
            }
        }
    }
}
