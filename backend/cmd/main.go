package main

import (
	"flag"
	"log"

	"github.com/namnn/p2p-backend/config"
	"github.com/namnn/p2p-backend/internal/services"
	"github.com/namnn/p2p-backend/internal/worker"
)

func main() {
	configPath := flag.String("config", "config.json", "Path to config file")
	flag.Parse()

	// Load config
	cfg, err := config.LoadConfig(*configPath)
	if err != nil {
		log.Fatalf("Failed to load config: %v", err)
	}

	log.Println("Config loaded successfully")
	log.Printf("Loop: %dms, BatchSize: %d, BingxPageSize: %d", cfg.LoopMs, cfg.BatchSize, cfg.BingxPageSize)
	log.Printf("Blacklist: %v", cfg.NicknameBlacklist)

	// Connect to database
	db, err := services.NewDatabaseService(cfg.DatabaseUrl)
	if err != nil {
		log.Fatalf("Failed to connect to database: %v", err)
	}
	defer db.Close()

	log.Println("Database connected successfully")

	// Start price updater worker
	updater := worker.NewPriceUpdater(cfg, db)
	updater.Run()
}
