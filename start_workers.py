#!/usr/bin/env python3
"""
AlgoBridge Trading Platform - Worker Startup Script
Starts all required background workers for the trading platform
"""

import subprocess
import time
import sys
import os
import signal
from multiprocessing import Process

def start_redis():
    """Start Redis server if not already running"""
    try:
        # Check if Redis is already running
        result = subprocess.run(['redis-cli', 'ping'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0 and 'PONG' in result.stdout:
            print("✅ Redis is already running")
            return True
    except:
        pass
    
    try:
        print("🚀 Starting Redis server...")
        subprocess.run(['redis-server', '--daemonize', 'yes', '--port', '6379'], check=True)
        time.sleep(2)  # Give Redis time to start
        
        # Verify Redis is running
        result = subprocess.run(['redis-cli', 'ping'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0 and 'PONG' in result.stdout:
            print("✅ Redis server started successfully")
            return True
        else:
            print("❌ Failed to start Redis server")
            return False
    except Exception as e:
        print(f"❌ Error starting Redis: {e}")
        return False

def start_celery_worker(queue_name, concurrency=2):
    """Start a Celery worker for a specific queue"""
    try:
        cmd = [
            'celery', '-A', 'backend.workers', 'worker',
            '--loglevel=info',
            f'--concurrency={concurrency}',
            f'--queues={queue_name}',
            f'--hostname=worker-{queue_name}@%h'
        ]
        
        print(f"🚀 Starting Celery worker for queue: {queue_name}")
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return process
    except Exception as e:
        print(f"❌ Error starting Celery worker for {queue_name}: {e}")
        return None

def start_celery_beat():
    """Start Celery beat scheduler for periodic tasks"""
    try:
        cmd = ['celery', '-A', 'backend.workers', 'beat', '--loglevel=info']
        print("🚀 Starting Celery beat scheduler...")
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return process
    except Exception as e:
        print(f"❌ Error starting Celery beat: {e}")
        return None

def start_flower_monitor():
    """Start Flower monitoring tool for Celery"""
    try:
        cmd = ['celery', '-A', 'backend.workers', 'flower', '--port=5555']
        print("🚀 Starting Flower monitoring on port 5555...")
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return process
    except Exception as e:
        print(f"❌ Error starting Flower monitor: {e}")
        return None

def cleanup_processes(processes):
    """Clean up all processes on exit"""
    print("\n🛑 Shutting down workers...")
    for name, process in processes.items():
        if process and process.poll() is None:
            print(f"Stopping {name}...")
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()

def main():
    """Main function to orchestrate worker startup"""
    print("🎯 AlgoBridge Trading Platform - Worker Startup")
    print("=" * 50)
    
    # Start Redis
    if not start_redis():
        print("❌ Cannot continue without Redis. Exiting.")
        sys.exit(1)
    
    # Start workers
    processes = {}
    
    # Define worker queues with their concurrency levels
    worker_configs = [
        ('trading', 4),        # High concurrency for trading operations
        ('user_management', 2), # Medium concurrency for user operations
        ('analysis', 2),       # Medium concurrency for analysis tasks
        ('notifications', 3)   # High concurrency for notifications
    ]
    
    # Start all Celery workers
    for queue_name, concurrency in worker_configs:
        process = start_celery_worker(queue_name, concurrency)
        if process:
            processes[f'worker_{queue_name}'] = process
    
    # Start Celery beat scheduler
    beat_process = start_celery_beat()
    if beat_process:
        processes['celery_beat'] = beat_process
    
    # Start Flower monitor (optional)
    flower_process = start_flower_monitor()
    if flower_process:
        processes['flower_monitor'] = flower_process
    
    if not processes:
        print("❌ No workers started successfully. Exiting.")
        sys.exit(1)
    
    print(f"\n✅ Started {len(processes)} background services")
    print("\n📊 Service Status:")
    for name in processes.keys():
        print(f"  • {name}: ✅ Running")
    
    print("\n🌐 Access Points:")
    print("  • Flower Monitor: http://localhost:5555")
    print("  • Redis: localhost:6379")
    print("\n💡 Press Ctrl+C to stop all services")
    
    # Set up signal handlers for graceful shutdown
    def signal_handler(signum, frame):
        cleanup_processes(processes)
        print("\n✅ All services stopped gracefully")
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Monitor processes
    try:
        while True:
            time.sleep(5)
            # Check if any process has died
            dead_processes = []
            for name, process in processes.items():
                if process.poll() is not None:
                    dead_processes.append(name)
            
            if dead_processes:
                print(f"\n⚠️  Detected dead processes: {', '.join(dead_processes)}")
                for name in dead_processes:
                    print(f"❌ {name} has stopped")
                    del processes[name]
                
                if not processes:
                    print("❌ All processes have stopped. Exiting.")
                    break
    
    except KeyboardInterrupt:
        pass
    
    cleanup_processes(processes)
    print("\n✅ Worker cleanup completed")

if __name__ == '__main__':
    main()