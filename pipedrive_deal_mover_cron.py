#!/usr/bin/env python3
"""
Pipedrive Deal Mover - GitHub Actions Version
Verschiebt Deals, die seit 2 Wochen in Stage 4 ohne Update sind, nach Stage 5
Archiviert Deals, die seit 3 Monaten ohne Update sind (außer geschützte Stages)
Nutzt Umgebungsvariablen für Credentials (sicher für GitHub Actions)
"""

import requests
from datetime import datetime, timedelta
import sys
import argparse
import os

# KONFIGURATION - Nutzt Umgebungsvariablen wenn verfügbar
API_TOKEN = os.getenv("PIPEDRIVE_TOKEN", "DEIN_PIPEDRIVE_API_TOKEN")
COMPANY_DOMAIN = os.getenv("PIPEDRIVE_DOMAIN", "deine-firma")
SOURCE_STAGE_ID = int(os.getenv("SOURCE_STAGE_ID", "4"))
TARGET_STAGE_ID = int(os.getenv("TARGET_STAGE_ID", "7"))
DAYS_WITHOUT_UPDATE = int(os.getenv("DAYS_WITHOUT_UPDATE", "14"))
DAYS_BEFORE_ARCHIVE = int(os.getenv("DAYS_BEFORE_ARCHIVE", "90"))

# Stages, die NICHT archiviert werden sollen
EXCLUDE_FROM_ARCHIVE = [5, 9, 6, 8]


def clean_company_domain(domain):
    """Bereinigt die Company Domain von unnötigen Teilen"""
    domain = domain.replace("https://", "").replace("http://", "")
    domain = domain.replace(".pipedrive.com", "")
    domain = domain.rstrip("/")
    return domain


# API Base URL - mit bereinigter Domain
COMPANY_DOMAIN = clean_company_domain(COMPANY_DOMAIN)
BASE_URL = f"https://{COMPANY_DOMAIN}.pipedrive.com/api/v1"


def get_deals_in_stage(stage_id):
    """Holt alle Deals in einer bestimmten Stage"""
    url = f"{BASE_URL}/deals"
    params = {
        "api_token": API_TOKEN,
        "stage_id": stage_id,
        "status": "open",
        "limit": 500
    }
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        
        if data.get("success"):
            return data.get("data", [])
        else:
            print(f"Fehler bei der API-Anfrage: {data}")
            if "error" in data:
                print(f"API-Fehlermeldung: {data.get('error')}")
            return []
    except requests.exceptions.HTTPError as e:
        print(f"HTTP-Fehler beim Abrufen der Deals: {e}")
        print(f"Status Code: {e.response.status_code}")
        if e.response.status_code == 401:
            print("HINWEIS: Bitte überprüfe deinen API-Token!")
        return []
    except requests.exceptions.RequestException as e:
        print(f"Netzwerk-Fehler beim Abrufen der Deals: {e}")
        return []


def get_all_open_deals():
    """Holt alle offenen Deals (über alle Stages)"""
    url = f"{BASE_URL}/deals"
    params = {
        "api_token": API_TOKEN,
        "status": "open",
        "limit": 500
    }
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        
        if data.get("success"):
            return data.get("data", [])
        else:
            return []
    except requests.exceptions.RequestException as e:
        print(f"Fehler beim Abrufen aller Deals: {e}")
        return []


def is_deal_outdated(deal, days=14):
    """Prüft, ob ein Deal seit X Tagen nicht aktualisiert wurde"""
    update_time_str = deal.get("update_time")
    
    if not update_time_str:
        return False
    
    try:
        update_time = datetime.strptime(update_time_str, "%Y-%m-%d %H:%M:%S")
        cutoff_date = datetime.now() - timedelta(days=days)
        return update_time < cutoff_date
    except ValueError as e:
        print(f"Fehler beim Parsen des Datums für Deal {deal.get('id')}: {e}")
        return False


def move_deal_to_stage(deal_id, target_stage_id):
    """Verschiebt einen Deal in eine andere Stage"""
    url = f"{BASE_URL}/deals/{deal_id}"
    params = {"api_token": API_TOKEN}
    data = {"stage_id": target_stage_id}
    
    try:
        response = requests.put(url, params=params, json=data)
        response.raise_for_status()
        result = response.json()
        
        if result.get("success"):
            return True
        else:
            print(f"Fehler beim Verschieben von Deal {deal_id}: {result}")
            return False
    except requests.exceptions.RequestException as e:
        print(f"Fehler beim Verschieben von Deal {deal_id}: {e}")
        return False


def archive_deal(deal_id):
    """Archiviert einen Deal (setzt Status auf 'lost')"""
    url = f"{BASE_URL}/deals/{deal_id}"
    params = {"api_token": API_TOKEN}
    data = {"status": "lost"}
    
    try:
        response = requests.put(url, params=params, json=data)
        response.raise_for_status()
        result = response.json()
        
        if result.get("success"):
            return True
        else:
            print(f"Fehler beim Archivieren von Deal {deal_id}: {result}")
            return False
    except requests.exceptions.RequestException as e:
        print(f"Fehler beim Archivieren von Deal {deal_id}: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description='Pipedrive Deal Mover')
    parser.add_argument('--auto-confirm', action='store_true', 
                       help='Automatisch bestätigen ohne Benutzerinteraktion (für Automation)')
    parser.add_argument('--dry-run', action='store_true',
                       help='Zeige nur was gemacht werden würde, ohne Änderungen vorzunehmen')
    args = parser.parse_args()
    
    print("=" * 60)
    print("Pipedrive Deal Mover")
    if args.dry_run:
        print("🧪 (DRY RUN - Keine Änderungen werden vorgenommen)")
    if args.auto_confirm:
        print("🤖 (AUTO-CONFIRM Modus)")
    print("=" * 60)
    
    # Validierung
    if API_TOKEN == "DEIN_PIPEDRIVE_API_TOKEN" or not API_TOKEN:
        print("❌ FEHLER: Kein API-Token gefunden!")
        print("Setze die Umgebungsvariable PIPEDRIVE_TOKEN oder trage den Token im Skript ein.")
        sys.exit(1)
    
    if COMPANY_DOMAIN == "deine-firma" or not COMPANY_DOMAIN:
        print("❌ FEHLER: Keine Company Domain gefunden!")
        print("Setze die Umgebungsvariable PIPEDRIVE_DOMAIN oder trage die Domain im Skript ein.")
        sys.exit(1)
    
    print(f"🌐 Verwende Pipedrive-Domain: {COMPANY_DOMAIN}.pipedrive.com")
    print(f"🔍 Suche nach Deals in Stage {SOURCE_STAGE_ID}, die seit {DAYS_WITHOUT_UPDATE} Tagen nicht aktualisiert wurden...\n")
    
    # TEIL 1: Deals verschieben
    deals = get_deals_in_stage(SOURCE_STAGE_ID)
    
    if not deals:
        print("ℹ️  Keine Deals in der angegebenen Stage gefunden.\n")
    else:
        print(f"✅ Gefunden: {len(deals)} Deal(s) in Stage {SOURCE_STAGE_ID}\n")
        
        outdated_deals = []
        for deal in deals:
            if is_deal_outdated(deal, DAYS_WITHOUT_UPDATE):
                outdated_deals.append(deal)
        
        if not outdated_deals:
            print(f"ℹ️  Keine Deals gefunden, die seit {DAYS_WITHOUT_UPDATE} Tagen ohne Update sind.\n")
        else:
            print(f"📋 Gefunden: {len(outdated_deals)} Deal(s), die seit {DAYS_WITHOUT_UPDATE} Tagen nicht aktualisiert wurden:")
            print("=" * 60)
            
            for i, deal in enumerate(outdated_deals, 1):
                deal_id = deal.get("id")
                deal_title = deal.get("title")
                update_time = deal.get("update_time")
                value = deal.get("value", 0)
                currency = deal.get("currency", "EUR")
                
                print(f"{i}. Deal #{deal_id}: {deal_title}")
                print(f"   Wert: {value} {currency}")
                print(f"   Letzte Aktualisierung: {update_time}")
                print()
            
            print("=" * 60)
            
            # Bestätigung
            if not args.auto_confirm and not args.dry_run:
                try:
                    confirmation = input(f"\n❓ Möchtest du diese {len(outdated_deals)} Deal(s) von Stage {SOURCE_STAGE_ID} nach Stage {TARGET_STAGE_ID} verschieben? (ja/nein): ")
                    if confirmation.lower() not in ['ja', 'j', 'yes', 'y']:
                        print("\n⚠️  Abgebrochen. Es wurden keine Deals verschoben.")
                        outdated_deals = []
                except KeyboardInterrupt:
                    print("\n\n⚠️  Abgebrochen. Es wurden keine Deals verschoben.")
                    outdated_deals = []
            
            if outdated_deals and not args.dry_run:
                print("\n🔄 Verschiebe Deals...\n")
                print("=" * 60)
                
                moved_count = 0
                for deal in outdated_deals:
                    deal_id = deal.get("id")
                    deal_title = deal.get("title")
                    
                    print(f"Deal #{deal_id}: {deal_title}")
                    
                    if move_deal_to_stage(deal_id, TARGET_STAGE_ID):
                        print(f"  ✅ Erfolgreich nach Stage {TARGET_STAGE_ID} verschoben\n")
                        moved_count += 1
                    else:
                        print(f"  ❌ Fehler beim Verschieben\n")
                
                print("=" * 60)
                print(f"📊 Zusammenfassung Teil 1: {moved_count} von {len(outdated_deals)} Deal(s) verschoben")
                print("=" * 60)
            elif outdated_deals and args.dry_run:
                print(f"\n🧪 [DRY RUN] Würde {len(outdated_deals)} Deal(s) verschieben")
    
    # TEIL 2: Archivierung alter Deals
    print("\n\n")
    print("=" * 60)
    print("TEIL 2: Archivierung alter Deals")
    print("=" * 60)
    print(f"🔍 Suche nach Deals, die seit {DAYS_BEFORE_ARCHIVE} Tagen ({DAYS_BEFORE_ARCHIVE//30} Monate) nicht aktualisiert wurden...\n")
    
    all_deals = get_all_open_deals()
    
    if not all_deals:
        print("ℹ️  Keine offenen Deals gefunden.")
    else:
        print(f"✅ Gefunden: {len(all_deals)} offene Deal(s) gesamt\n")
        
        deals_to_archive = []
        excluded_deals = []
        
        for deal in all_deals:
            stage_id = deal.get("stage_id")
            
            if stage_id in EXCLUDE_FROM_ARCHIVE:
                excluded_deals.append(deal)
                continue
            
            if is_deal_outdated(deal, DAYS_BEFORE_ARCHIVE):
                deals_to_archive.append(deal)
        
        if excluded_deals:
            print(f"🛡️  {len(excluded_deals)} Deal(s) werden übersprungen (in geschützten Stages: {EXCLUDE_FROM_ARCHIVE})\n")
        
        if not deals_to_archive:
            print(f"ℹ️  Keine Deals gefunden, die seit {DAYS_BEFORE_ARCHIVE} Tagen ohne Update sind.")
        else:
            print(f"📋 Gefunden: {len(deals_to_archive)} Deal(s), die seit {DAYS_BEFORE_ARCHIVE} Tagen nicht aktualisiert wurden:\n")
            print("=" * 60)
            
            for i, deal in enumerate(deals_to_archive, 1):
                deal_id = deal.get("id")
                deal_title = deal.get("title")
                update_time = deal.get("update_time")
                value = deal.get("value", 0)
                currency = deal.get("currency", "EUR")
                stage_id = deal.get("stage_id", "?")
                
                stage_info = deal.get("stage")
                if isinstance(stage_info, dict):
                    stage_name = stage_info.get("name", f"Stage ID {stage_id}")
                else:
                    stage_name = f"Stage ID {stage_id}"
                
                print(f"{i}. Deal #{deal_id}: {deal_title}")
                print(f"   Stage: {stage_name} (ID: {stage_id})")
                print(f"   Wert: {value} {currency}")
                print(f"   Letzte Aktualisierung: {update_time}")
                print()
            
            print("=" * 60)
            
            # Bestätigung
            if not args.auto_confirm and not args.dry_run:
                try:
                    confirmation = input(f"\n❓ Möchtest du diese {len(deals_to_archive)} Deal(s) archivieren (als 'verloren' markieren)? (ja/nein): ")
                    if confirmation.lower() not in ['ja', 'j', 'yes', 'y']:
                        print("\n⚠️  Archivierung abgebrochen.")
                        deals_to_archive = []
                except KeyboardInterrupt:
                    print("\n\n⚠️  Archivierung abgebrochen.")
                    deals_to_archive = []
            
            if deals_to_archive and not args.dry_run:
                print("\n🗄️  Archiviere Deals...\n")
                print("=" * 60)
                
                archived_count = 0
                for deal in deals_to_archive:
                    deal_id = deal.get("id")
                    deal_title = deal.get("title")
                    
                    print(f"Deal #{deal_id}: {deal_title}")
                    
                    if archive_deal(deal_id):
                        print(f"  ✅ Erfolgreich archiviert\n")
                        archived_count += 1
                    else:
                        print(f"  ❌ Fehler beim Archivieren\n")
                
                print("=" * 60)
                print(f"📊 Zusammenfassung Teil 2: {archived_count} von {len(deals_to_archive)} Deal(s) archiviert")
                print("=" * 60)
            elif deals_to_archive and args.dry_run:
                print(f"\n🧪 [DRY RUN] Würde {len(deals_to_archive)} Deal(s) archivieren")
    
    print("\n✅ Fertig!")


if __name__ == "__main__":
    main()
