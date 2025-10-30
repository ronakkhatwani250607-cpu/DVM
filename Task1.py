
import csv
import uuid
import datetime
import sys
import os
from collections import deque, defaultdict

BASE_DIR = os.path.dirname(__file__)
STATIONS_CSV = os.path.join(BASE_DIR, "stations.csv")
LINES_CSV = os.path.join(BASE_DIR, "lines.csv")
TICKETS_CSV = os.path.join(BASE_DIR, "tickets.csv")

class Station:
    def __init__(self, station_id, name):
        self.id = station_id
        self.name = name

    def __repr__(self):
        return f"Station({self.id}, {self.name})"

class Line:
    def __init__(self, line_id, name, station_ids):
        self.id = line_id
        self.name = name
        self.station_ids = list(station_ids)  # ordered list

    def __repr__(self):
        return f"Line({self.id}, {self.name})"

class MetroNetwork:
    def __init__(self):
        self.stations = {}    # id --> Station
        self.lines = {}       # id --> Line
        self.adj = defaultdict(list)  # station_id --> list of neighboring station_ids (graph)
        self.station_to_lines = defaultdict(set)  # station_id --> set of line_ids

    def load_from_csv(self, stations_csv, lines_csv):
        with open(stations_csv, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for r in reader:
                self.stations[r["station_id"]] = Station(r["station_id"], r["station_name"])

        with open(lines_csv, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for r in reader:
                sids = [s.strip() for s in r["stations_seq"].split(";") if s.strip()]
                line = Line(r["line_id"], r["line_name"], sids)
                self.lines[line.id] = line
                for i in range(len(sids)):
                    sid = sids[i]
                    self.station_to_lines[sid].add(line.id)


                    if i > 0:
                        prev = sids[i-1]
                        self.adj[sid].append(prev)
                    if i < len(sids)-1:
                        nxt = sids[i+1]
                        self.adj[sid].append(nxt)

                        

    def list_stations(self):
        return sorted(self.stations.values(), key=lambda s: s.name)

    def shortest_path(self, origin_id, dest_id):

        if origin_id == dest_id:
            return [origin_id]
        queue = deque([origin_id])
        prev = {origin_id: None}
        while queue:
            cur = queue.popleft()
            for nb in self.adj[cur]:
                if nb not in prev:
                    prev[nb] = cur
                    if nb == dest_id:

                        path = [dest_id]
                        while prev[path[-1]] is not None:
                            path.append(prev[path[-1]])
                        path.reverse()
                        return path
                    queue.append(nb)
        return None  

    def path_with_lines(self, path):
        

        if not path or len(path) == 0:
            return []
        segments = []

        current_line = None
        seg_start = path[0]
        seg_stations = [seg_start]
        for i in range(1, len(path)):
            a = path[i-1]
            b = path[i]
            common = self.station_to_lines[a].intersection(self.station_to_lines[b])
            chosen_line = None
            if common:

                if current_line and current_line in common:
                    chosen_line = current_line
                else:
                    chosen_line = next(iter(common))
            else:

                chosen_line = None
            if chosen_line != current_line:

                if current_line is not None:
                    segments.append((current_line, seg_start, path[i-1], list(seg_stations)))
                    seg_start = a
                    seg_stations = [a]
                current_line = chosen_line
            seg_stations.append(b)

        segments.append((current_line, seg_start, path[-1], list(seg_stations)))
        return segments

class Ticket:
    def __init__(self, origin_id, origin_name, dest_id, dest_name, price, path_stations, path_lines):
        self.ticket_id = str(uuid.uuid4())
        self.origin_id = origin_id
        self.origin_name = origin_name
        self.dest_id = dest_id
        self.dest_name = dest_name
        self.price = price
        self.stations_crossed = max(0, len(path_stations)-1)
        self.path_stations = path_stations
        self.path_lines = path_lines
        self.purchase_time = datetime.datetime.now().isoformat(timespec='seconds')

    def to_csv_row(self):
        return [
            self.ticket_id, self.origin_id, self.origin_name, self.dest_id, self.dest_name,
            f"{self.price:.2f}", str(self.stations_crossed),
            ";".join(self.path_stations),
            json_safe_lines(self.path_lines),
            self.purchase_time
        ]

def json_safe_lines(path_lines):


    items = []
    for (lid, start, end, stations) in path_lines:
        lid_str = lid if lid is not None else "NONE"
        items.append(f"{lid_str}:{start}->{end}")
    return "|".join(items)

def load_tickets(tickets_csv):
    tickets = []
    if not os.path.exists(tickets_csv):
        return tickets
    with open(tickets_csv, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for r in reader:
            tickets.append(r)
    return tickets

def append_ticket_to_csv(tickets_csv, ticket_obj):

    file_exists = os.path.exists(tickets_csv)
    with open(tickets_csv, "a", newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(ticket_obj.to_csv_row())

def format_price(stations_crossed):

    base_fare = 10.0
    per_station = 5.0
    return base_fare + per_station * stations_crossed

def print_instructions_for_path(network, path, path_lines):
    print("\n--- Journey Instructions ---")
    print(f"Total stations to be crossed: {len(path)-1}")
    print("Follow these steps:")
    step = 1
    for (line_id, start, end, stations) in path_lines:
        line_name = network.lines[line_id].name if line_id and line_id in network.lines else "Unknown Line"
        print(f" {step}. Board {line_name} at {network.stations[stations[0]].name} ({stations[0]})")
        if len(stations) > 1:
            for s in stations[1:]:
                print(f"    -> Next: {network.stations[s].name} ({s})")
        print(f"    Ride until {network.stations[stations[-1]].name} ({stations[-1]})")

        step += 1
        if step <= len(path_lines):
            next_line = path_lines[step-1][0]
            if next_line != line_id:
                try:
                    next_line_name = network.lines[next_line].name if next_line in network.lines else "Unknown Line"
                except Exception:
                    next_line_name = "Unknown Line"
                print(f"    CHANGE LINES at {network.stations[stations[-1]].name} to {next_line_name}")
    print("--- End of Instructions ---\n")

def ensure_csvs_exist():

    if not os.path.exists(STATIONS_CSV) or not os.path.exists(LINES_CSV):
        print("One or more data CSVs are missing. Creating sample CSV files for demo network.")
        with open(STATIONS_CSV, "w", newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["station_id", "station_name"])
            writer.writerows([
                ("S1", "Central"),
                ("S2", "Museum"),
                ("S3", "City Hall"),
                ("S4", "Harbour"),
                ("S5", "Parkside"),
                ("S6", "Oakwood"),
                ("S7", "Hilltop"),
                ("S8", "Greenfield"),
                ("S9", "University"),
                ("S10", "Airport"),
                ("S11", "Riverside"),
                ("S12", "Westend"),
            ])
        with open(LINES_CSV, "w", newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["line_id", "line_name", "stations_seq"])
            writer.writerows([
                ("L1", "Blue Line", "S1;S2;S3;S4;S5;S6"),
                ("L2", "Red Line",  "S7;S3;S8;S9;S10"),
                ("L3", "Green Line","S11;S5;S12;S9"),
            ])
    if not os.path.exists(TICKETS_CSV):
        with open(TICKETS_CSV, "w", newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["ticket_id","origin_id","origin_name","destination_id","destination_name","price","stations_crossed","path_stations","path_lines","purchase_time"])

def main():
    ensure_csvs_exist()
    network = MetroNetwork()
    try:
        network.load_from_csv(STATIONS_CSV, LINES_CSV)
    except Exception as e:
        print("Failed to load CSVs:", e)
        sys.exit(1)

    while True:
        print("\nMetro Ticket Purchasing System")
        print("1. List all stations")
        print("2. Purchase ticket")
        print("3. Show purchased tickets")
        print("4. Exit")
        choice = input("Choose an option (1-4): ").strip()
        if choice == "1":
            stations = network.list_stations()
            print("\nAvailable Stations:")
            for s in stations:
                print(f" - {s.name} ({s.id})")
        elif choice == "2":
            origin = input("Enter origin station id (e.g. S1): ").strip()
            dest = input("Enter destination station id (e.g. S9): ").strip()
            if origin not in network.stations or dest not in network.stations:
                print("Invalid origin or destination station id. Use option 1 to view stations.")
                continue
            path = network.shortest_path(origin, dest)
            if path is None:
                print("No path found between the stations.")
                continue
            path_lines = network.path_with_lines(path)
            price = format_price(len(path)-1)

            print(f"\nShortest path found: {' -> '.join([network.stations[s].name for s in path])}")
            print(f"Stations crossed: {len(path)-1}; Price: Rs {price:.2f}")
            print_instructions_for_path(network, path, path_lines)
            confirm = input("Confirm purchase? (y/n): ").strip().lower()
            if confirm == "y":
                t = Ticket(origin, network.stations[origin].name, dest, network.stations[dest].name, price, path, path_lines)
                append_ticket_to_csv(TICKETS_CSV, t)
                print(f"Ticket purchased successfully. Ticket ID: {t.ticket_id}")
            else:
                print("Purchase cancelled.")
        elif choice == "3":
            tickets = load_tickets(TICKETS_CSV)
            if not tickets:
                print("No tickets purchased yet.")
            else:
                print("\nPurchased Tickets:")
                for r in tickets:
                    print(f" - ID: {r['ticket_id']} | {r['origin_name']} ({r['origin_id']}) -> {r['destination_name']} ({r['destination_id']}) | Price: Rs {r['price']} | Bought: {r['purchase_time']}")
        elif choice == "4":
            print("Goodbye!")
            break
        else:
            print("Invalid option. Try again.")

if __name__ == '__main__':
    main()