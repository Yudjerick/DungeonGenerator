using System;
using System.Collections.Generic;
using UnityEngine;
using Random = UnityEngine.Random;

namespace DungeonGeneration
{
    /// <summary>
    /// Places each room so that one of its doors faces a free door of an already placed room,
    /// as close as possible. This keeps corridors short and mostly straight.
    /// Rooms that can't be attached this way (the first room, or no free spot near any door)
    /// are placed by <see cref="PushRoomPlacingStrategy"/>.
    /// </summary>
    public class FacingDoorsRoomPlacingStrategy : RoomPlacingStrategy
    {
        /// <summary>Door cell and the direction pointing out of the room, both in floor grid space</summary>
        private struct Door
        {
            public Vector2Int Cell;
            public Vector2Int Outward;
        }

        private struct Candidate
        {
            public int X;
            public int Z;
            public int Rotation;
            public Vector2Int AttachedDoorCell;
            public Vector2Int NewDoorCell;
        }

        private readonly int _minCorridorLength;
        private readonly int _maxCorridorLength;
        private readonly int _maxSideOffset;
        private readonly float _turnPenalty;

        private readonly PushRoomPlacingStrategy _fallback = new PushRoomPlacingStrategy();
        private readonly Dictionary<RoomData, List<Door>> _prefabDoors = new Dictionary<RoomData, List<Door>>();
        private readonly HashSet<Vector2Int> _usedDoorCells = new HashSet<Vector2Int>();
        private readonly List<Candidate> _bestCandidates = new List<Candidate>();

        /// <param name="minCorridorLength">
        /// Minimal corridor length in cells between facing doors. 1 means the doors share one corridor cell
        /// </param>
        /// <param name="maxCorridorLength">Maximal corridor length in cells to try along the door direction</param>
        /// <param name="maxSideOffset">
        /// How many cells the new door may be shifted sideways from the line of the existing door.
        /// Shifted doors need a corridor with two turns, so they are used only when straight placement fails
        /// </param>
        /// <param name="turnPenalty">Cost of one corridor turn, in cells, when comparing placements</param>
        public FacingDoorsRoomPlacingStrategy(int minCorridorLength, int maxCorridorLength, int maxSideOffset, float turnPenalty)
        {
            _minCorridorLength = Mathf.Max(1, minCorridorLength);
            _maxCorridorLength = Mathf.Max(_minCorridorLength, maxCorridorLength);
            _maxSideOffset = Mathf.Max(0, maxSideOffset);
            _turnPenalty = Mathf.Max(0f, turnPenalty);
        }

        public override void PlaceAllRooms(int y, FloorGenerator fg)
        {
            _usedDoorCells.Clear();
            foreach (RoomData room in fg.RoomRefs)
            {
                if (!TryPlaceFacingDoor(room, fg))
                {
                    _fallback.TryPlaceRoom(room, fg);
                }
            }
        }

        private bool TryPlaceFacingDoor(RoomData room, FloorGenerator fg)
        {
            List<Door> newRoomDoors = GetPrefabDoors(room, fg.GridCellSize);
            if (newRoomDoors.Count == 0)
            {
                return false;
            }
            CollectPlacedDoors(room.TransitionGroupId, fg, out List<Door> freeDoors, out HashSet<Vector2Int> allDoorCells);
            if (freeDoors.Count == 0)
            {
                return false;
            }

            float bestCost = float.MaxValue;
            _bestCandidates.Clear();
            int rotationCount = room.RandomRotation ? 4 : 1;

            foreach (Door existing in freeDoors)
            {
                Vector2Int side = new Vector2Int(-existing.Outward.y, existing.Outward.x);
                Vector2Int requiredOutward = -existing.Outward;

                for (int rotation = 0; rotation < rotationCount; rotation++)
                {
                    GetFootprint(room, rotation, out _, out _, out int xOffset, out int zOffset);
                    foreach (Door newDoor in newRoomDoors)
                    {
                        if (RotateCell(newDoor.Outward, rotation) != requiredOutward)
                        {
                            continue;
                        }
                        Vector2Int doorFromRoomCorner = RotateCell(newDoor.Cell, rotation) + new Vector2Int(xOffset, zOffset);

                        for (int length = _minCorridorLength; length <= _maxCorridorLength; length++)
                        {
                            int forward = length - 1;
                            for (int offset = -_maxSideOffset; offset <= _maxSideOffset; offset++)
                            {
                                if (offset != 0 && forward == 0)
                                {
                                    // Doors side by side don't face each other
                                    continue;
                                }
                                float cost = length + Math.Abs(offset) + (offset != 0 ? 2 * _turnPenalty : 0f);
                                if (cost > bestCost)
                                {
                                    continue;
                                }

                                Vector2Int newDoorCell = existing.Cell + existing.Outward * forward + side * offset;
                                if (forward > 0 && allDoorCells.Contains(newDoorCell))
                                {
                                    // Would merge with a doorway of some other room
                                    continue;
                                }
                                int x = newDoorCell.x - doorFromRoomCorner.x;
                                int z = newDoorCell.y - doorFromRoomCorner.y;
                                if (!CanPlaceRoom(x, z, room, rotation, fg))
                                {
                                    continue;
                                }

                                if (cost < bestCost)
                                {
                                    bestCost = cost;
                                    _bestCandidates.Clear();
                                }
                                _bestCandidates.Add(new Candidate
                                {
                                    X = x,
                                    Z = z,
                                    Rotation = rotation,
                                    AttachedDoorCell = existing.Cell,
                                    NewDoorCell = newDoorCell
                                });
                            }
                        }
                    }
                }
            }

            if (_bestCandidates.Count == 0)
            {
                return false;
            }

            Candidate chosen = _bestCandidates[Random.Range(0, _bestCandidates.Count)];
            PlaceRoom(chosen.X, chosen.Z, room, chosen.Rotation, fg);
            PlaceAssociatedRooms(chosen.X, chosen.Z, room, chosen.Rotation, fg);
            _usedDoorCells.Add(chosen.AttachedDoorCell);
            _usedDoorCells.Add(chosen.NewDoorCell);
            return true;
        }

        /// <summary>
        /// Doors of rooms already on the floor. Free doors are those of the same transition group
        /// that no room was attached to yet and whose doorway cell is still open
        /// </summary>
        private void CollectPlacedDoors(int transitionGroupId, FloorGenerator fg, out List<Door> freeDoors, out HashSet<Vector2Int> allDoorCells)
        {
            freeDoors = new List<Door>();
            allDoorCells = new HashSet<Vector2Int>();
            foreach (RoomData placed in fg.Rooms)
            {
                foreach (DoorData doorData in placed.AvailableDoors)
                {
                    if (doorData.Transform == null)
                    {
                        continue;
                    }
                    Vector3 position = doorData.Transform.position / fg.GridCellSize;
                    Vector3 forward = doorData.Transform.forward;
                    var door = new Door
                    {
                        Cell = new Vector2Int(Mathf.RoundToInt(position.x) - fg.ClusterZeroX, Mathf.RoundToInt(position.z) - fg.ClusterZeroZ),
                        Outward = new Vector2Int(-Mathf.RoundToInt(forward.x), -Mathf.RoundToInt(forward.z))
                    };
                    allDoorCells.Add(door.Cell);

                    if (placed.TransitionGroupId != transitionGroupId || _usedDoorCells.Contains(door.Cell))
                    {
                        continue;
                    }
                    if (door.Cell.x < 0 || door.Cell.x >= fg.DungeonWidth || door.Cell.y < 0 || door.Cell.y >= fg.DungeonDepth
                        || fg.SolidMap[door.Cell.x, door.Cell.y])
                    {
                        continue;
                    }
                    freeDoors.Add(door);
                }
            }
        }

        /// <summary>
        /// Door cells and directions of a room prefab relative to its pivot cell, before rotation
        /// </summary>
        private List<Door> GetPrefabDoors(RoomData roomRef, float gridCellSize)
        {
            if (_prefabDoors.TryGetValue(roomRef, out List<Door> doors))
            {
                return doors;
            }
            doors = new List<Door>();
            Transform root = roomRef.transform;
            foreach (DoorData doorData in roomRef.AvailableDoors)
            {
                if (doorData.Transform == null)
                {
                    continue;
                }
                Vector3 local = root.InverseTransformPoint(doorData.Transform.position) / gridCellSize;
                Vector3 forward = root.InverseTransformDirection(doorData.Transform.forward);
                doors.Add(new Door
                {
                    Cell = new Vector2Int(Mathf.RoundToInt(local.x), Mathf.RoundToInt(local.z)),
                    Outward = new Vector2Int(-Mathf.RoundToInt(forward.x), -Mathf.RoundToInt(forward.z))
                });
            }
            _prefabDoors[roomRef] = doors;
            return doors;
        }
    }
}
