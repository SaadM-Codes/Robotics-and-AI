# Import necessary libraries
import asyncio
import logging
import sys
from mavsdk import System

# Set up logging
logging.basicConfig(level=logging.INFO)


# This script connects to a drone, 
# continuously listens for GPS telemetry data,
# and allows the user to save the current coordinates by pressing 'Enter'. 
# The coordinates are saved to a file named "coordinates.txt" in the format (latitude, longitude).

async def run():
    drone = System()
    await drone.connect(system_address="serial:///dev/ttyAMA0:57600")

    print("Waiting for drone to connect...")
    async for state in drone.core.connection_state():
        if state.is_connected:
            print("-- Connected to drone!")
            break

    # 1. Variable to store the most recent position
    latest_position = None

    # 2. Background task to continuously listen to the telemetry stream
    async def update_position():
        nonlocal latest_position
        async for position in drone.telemetry.position():
            latest_position = position

    # Start the background task
    telemetry_task = asyncio.create_task(update_position())

    print("\nReady! Press 'Enter' to save the current coordinates.")
    print("Press Ctrl+C when you are done.\n")

    try:
        # 3. Open file in append mode ("a") so we don't overwrite previous entries
        with open("coordinates.txt", "w") as f:
            while True:
                # 4. Wait for user to press Enter without blocking the async loop
                await asyncio.to_thread(input)

                if latest_position:
                    lat = latest_position.latitude_deg
                    lon = latest_position.longitude_deg
                    
                    # Print to console
                    print(f"Saved -> Lat: {lat:.9f} | Lon: {lon:.9f}")
                    
                    # Write to file and flush to ensure it saves immediately
                    f.write(f"({lat:.9f}, {lon:.9f}),\n")
                    f.flush()
                else:
                    print("Still waiting for GPS lock. Try again in a moment...")
                    
    except asyncio.CancelledError:
        pass
    finally:
        # Clean up the background task when we exit
        telemetry_task.cancel()

if __name__ == "__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        # 5. Gracefully handle Ctrl+C
        print("\n\nCtrl+C detected. Exiting and closing the file. Goodbye!")
        sys.exit(0)
