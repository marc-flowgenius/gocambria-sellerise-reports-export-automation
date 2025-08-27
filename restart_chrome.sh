#!/bin/bash

echo "🔄 Restarting Chrome container..."

# Stop the chrome service
echo "🛑 Stopping Chrome container..."
docker-compose stop chrome

if [ $? -eq 0 ]; then
    echo "✅ Chrome container stopped successfully"
else
    echo "⚠️ Chrome container stop had issues, continuing..."
fi

# Start the chrome service
echo "🚀 Starting Chrome container..."
docker-compose start chrome

if [ $? -eq 0 ]; then
    echo "✅ Chrome container started successfully"
    echo "⏳ Waiting for container to be ready..."
    sleep 8
    echo "🎉 Chrome container restart completed!"
    exit 0
else
    echo "❌ Failed to start Chrome container"
    exit 1
fi