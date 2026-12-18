namespace DungeonGeneration
{
    /// <summary>
    /// Which <see cref="RoomPlacingStrategy"/> a floor generator uses
    /// </summary>
    public enum RoomPlacingMode
    {
        /// <summary>Rooms start at the floor center and are pushed outwards until they fit</summary>
        Push,
        /// <summary>Rooms are placed at random free positions</summary>
        Random,
        /// <summary>Rooms are attached so that their doors face doors of already placed rooms</summary>
        FacingDoors
    }
}
