using UnityEngine;
using Random = UnityEngine.Random;

namespace DungeonGeneration
{
    /// <summary>
    /// Starts each room at the floor center and pushes it in a random direction until it fits
    /// </summary>
    public class PushRoomPlacingStrategy : RoomPlacingStrategy
    {
        public override void PlaceAllRooms(int y, FloorGenerator fg)
        {
            foreach (RoomData room in fg.RoomRefs)
            {
                TryPlaceRoom(room, fg);
            }
        }

        /// <returns>false if the room didn't fit and was skipped</returns>
        public bool TryPlaceRoom(RoomData room, FloorGenerator fg)
        {
            Vector3 randomDirection = Random.insideUnitCircle.normalized;
            int centerX = fg.DungeonWidth / 2;
            int centerZ = fg.DungeonDepth / 2;
            int x = centerX;
            int z = centerZ;
            int rotationsCount = Random.Range(0, 3);
            int tryCount = 1;
            while (!CanPlaceRoom(x, z, room, rotationsCount, fg))
            {
                if (tryCount > 10000)
                {
                    return false;
                }
                tryCount++;
                x = centerX + (int)(randomDirection.x * tryCount);
                z = centerZ + (int)(randomDirection.y * tryCount);
            }
            PlaceRoom(x, z, room, rotationsCount, fg);
            PlaceAssociatedRooms(x, z, room, rotationsCount, fg);
            return true;
        }
    }
}
