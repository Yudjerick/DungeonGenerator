using UnityEngine;

namespace DungeonGeneration
{
    public abstract class RoomPlacingStrategy
    {
        /// <summary>
        /// Rotation (in 90 degree steps, 0..3) the room will actually be placed with
        /// </summary>
        public static int EffectiveRotation(RoomData room, int rotationsCount)
        {
            if (!room.RandomRotation)
            {
                return 0;
            }
            return ((rotationsCount % 4) + 4) % 4;
        }

        /// <summary>
        /// Size of the rotated room on the grid and offset from its lower-left cell (x, z)
        /// to the room's pivot cell, where the instance is positioned
        /// </summary>
        public static void GetFootprint(RoomData room, int rotation, out int width, out int depth, out int xOffset, out int zOffset)
        {
            width = room.Width;
            depth = room.Depth;
            if (rotation % 2 != 0)
            {
                width = room.Depth;
                depth = room.Width;
            }
            xOffset = rotation == 2 || rotation == 3 ? width - 1 : 0;
            zOffset = rotation == 1 || rotation == 2 ? depth - 1 : 0;
        }

        /// <summary>
        /// Rotates a cell offset or a direction the same way Quaternion.Euler(0, 90 * rotation, 0) does
        /// </summary>
        public static Vector2Int RotateCell(Vector2Int cell, int rotation)
        {
            switch (rotation)
            {
                case 1: return new Vector2Int(cell.y, -cell.x);
                case 2: return new Vector2Int(-cell.x, -cell.y);
                case 3: return new Vector2Int(-cell.y, cell.x);
                default: return cell;
            }
        }

        public bool CanPlaceRoom(int x, int z, RoomData room, int rotationsCount, FloorGenerator floorGenerator)
        {
            int rotation = EffectiveRotation(room, rotationsCount);
            GetFootprint(room, rotation, out int width, out int depth, out _, out _);
            int gap = floorGenerator.Gap;
            if (x + width + gap >= floorGenerator.DungeonWidth || z + depth + gap >= floorGenerator.DungeonDepth)
            {
                return false;
            }
            if (x - gap < 0 || z - gap < 0)
            {
                return false;
            }
            for (int i = -gap; i < width + gap; i++)
            {
                for (int k = -gap; k < depth + gap; k++)
                {
                    if (floorGenerator.SolidMap[x + i, z + k])
                    {
                        return false;
                    }
                }
            }
            return true;
        }

        public RoomData PlaceRoom(int x, int z, RoomData roomRef, int rotationsCount, FloorGenerator fg)
        {
            int rotation = EffectiveRotation(roomRef, rotationsCount);
            GetFootprint(roomRef, rotation, out int width, out int depth, out int xOffset, out int zOffset);
            for (int i = 0; i < width; i++)
            {
                for (int k = 0; k < depth; k++)
                {
                    fg.SolidMap[x + i, z + k] = true;
                }
            }
            var roomInstance = Object.Instantiate(roomRef, new Vector3((fg.ClusterZeroX + x + xOffset) * fg.GridCellSize,
                fg.LevelY, (fg.ClusterZeroZ + z + zOffset) * fg.GridCellSize), Quaternion.Euler(0, 90 * rotation, 0), fg.Floor.transform);
            roomInstance.Initialize(fg);

            fg.Rooms.Add(roomInstance);
            return roomInstance;
        }

        /// <summary>
        /// Places rooms that must accompany the given room on other floors (e.g. the lower end of a ladder)
        /// </summary>
        protected void PlaceAssociatedRooms(int x, int z, RoomData room, int rotationsCount, FloorGenerator fg)
        {
            foreach (var extraRoom in room.AssociatedRooms)
            {
                PlaceRoom(x, z, extraRoom.ExtraRoom, rotationsCount, fg.DungeonGenerator.floorGenerators[fg.FloorIndex + extraRoom.FloorOffset]);
            }
        }

        public abstract void PlaceAllRooms(int y, FloorGenerator fg);
    }
}
