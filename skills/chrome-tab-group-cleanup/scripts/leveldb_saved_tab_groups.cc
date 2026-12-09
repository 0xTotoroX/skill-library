/**
 * Low-level LevelDB helper for Chrome saved tab group entities.
 *
 * Keep unknown protobuf fields intact. Only rewrite the fields needed for
 * unpinning, merging, deleting, and orphan cleanup.
 */

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <memory>
#include <set>
#include <sstream>
#include <string>
#include <vector>

#include "leveldb/db.h"
#include "leveldb/iterator.h"
#include "leveldb/options.h"
#include "leveldb/write_batch.h"

namespace {

constexpr const char* kPrefix = "saved_tab_group-";
constexpr const char* kDataPrefix = "saved_tab_group-dt-";
constexpr const char* kMetaPrefix = "saved_tab_group-md-";

struct Field {
  uint64_t number = 0;
  uint64_t wire = 0;
  std::string raw;
  std::string payload;
};

struct TabTarget {
  std::string group_guid;
  uint64_t position = 0;
};

bool StartsWith(const std::string& s, const std::string& prefix) {
  return s.rfind(prefix, 0) == 0;
}

bool ReadVarint(const std::string& s, size_t& pos, uint64_t& out) {
  out = 0;
  int shift = 0;
  while (pos < s.size() && shift <= 63) {
    const uint8_t b = static_cast<uint8_t>(s[pos++]);
    out |= static_cast<uint64_t>(b & 0x7f) << shift;
    if ((b & 0x80) == 0) return true;
    shift += 7;
  }
  return false;
}

std::string Varint(uint64_t v) {
  std::string out;
  while (v >= 0x80) {
    out.push_back(static_cast<char>((v & 0x7f) | 0x80));
    v >>= 7;
  }
  out.push_back(static_cast<char>(v));
  return out;
}

bool ParseFields(const std::string& s, std::vector<Field>& fields) {
  size_t pos = 0;
  while (pos < s.size()) {
    const size_t start = pos;
    uint64_t tag = 0;
    if (!ReadVarint(s, pos, tag)) return false;
    Field f;
    f.number = tag >> 3;
    f.wire = tag & 7;
    if (f.wire == 0) {
      const size_t payload_start = pos;
      uint64_t ignored = 0;
      if (!ReadVarint(s, pos, ignored)) return false;
      f.payload = s.substr(payload_start, pos - payload_start);
    } else if (f.wire == 1) {
      if (pos + 8 > s.size()) return false;
      f.payload = s.substr(pos, 8);
      pos += 8;
    } else if (f.wire == 2) {
      uint64_t len = 0;
      if (!ReadVarint(s, pos, len)) return false;
      if (len > s.size() - pos) return false;
      f.payload = s.substr(pos, static_cast<size_t>(len));
      pos += static_cast<size_t>(len);
    } else if (f.wire == 5) {
      if (pos + 4 > s.size()) return false;
      f.payload = s.substr(pos, 4);
      pos += 4;
    } else {
      return false;
    }
    f.raw = s.substr(start, pos - start);
    fields.push_back(std::move(f));
  }
  return true;
}

std::string PackField(uint64_t number, uint64_t wire,
                      const std::string& payload) {
  std::string out = Varint((number << 3) | wire);
  if (wire == 2) out += Varint(payload.size());
  out += payload;
  return out;
}

std::string Repack(const std::vector<Field>& fields) {
  std::string out;
  for (const auto& f : fields) out += f.raw;
  return out;
}

uint64_t NowWindowsEpochMicros() {
  using namespace std::chrono;
  const auto unix_micros =
      duration_cast<microseconds>(system_clock::now().time_since_epoch())
          .count();
  return static_cast<uint64_t>(unix_micros + 11644473600000000ULL);
}

void PrintHex(leveldb::Slice s) {
  static const char hex[] = "0123456789abcdef";
  for (size_t i = 0; i < s.size(); ++i) {
    const auto c = static_cast<unsigned char>(s.data()[i]);
    std::cout << hex[c >> 4] << hex[c & 15];
  }
}

std::set<std::string> ReadGuidSet(const std::string& path) {
  std::ifstream in(path);
  std::set<std::string> out;
  std::string line;
  while (std::getline(in, line)) {
    if (!line.empty() && line.back() == '\r') line.pop_back();
    if (!line.empty()) out.insert(line);
  }
  return out;
}

std::map<std::string, TabTarget> ReadTargets(const std::string& path) {
  std::ifstream in(path);
  std::map<std::string, TabTarget> out;
  std::string line;
  while (std::getline(in, line)) {
    if (line.empty()) continue;
    std::istringstream ss(line);
    std::string tab_guid;
    TabTarget target;
    if (ss >> tab_guid >> target.group_guid >> target.position) {
      out[tab_guid] = target;
    }
  }
  return out;
}

std::unique_ptr<leveldb::DB> OpenDb(const std::string& path) {
  leveldb::DB* raw_db = nullptr;
  leveldb::Options options;
  options.create_if_missing = false;
  const auto status = leveldb::DB::Open(options, path, &raw_db);
  if (!status.ok()) {
    std::cerr << status.ToString() << "\n";
    return nullptr;
  }
  return std::unique_ptr<leveldb::DB>(raw_db);
}

bool RemovePinnedPosition(std::string& value) {
  std::vector<Field> outer;
  if (!ParseFields(value, outer)) return false;

  bool changed = false;
  for (auto& outer_field : outer) {
    if (!(outer_field.number == 2 && outer_field.wire == 2)) continue;
    std::vector<Field> specifics;
    if (!ParseFields(outer_field.payload, specifics)) return false;
    bool specifics_changed = false;

    for (auto& specifics_field : specifics) {
      if (!(specifics_field.number == 4 && specifics_field.wire == 2)) continue;
      std::vector<Field> group_data;
      if (!ParseFields(specifics_field.payload, group_data)) return false;

      std::vector<Field> kept;
      kept.reserve(group_data.size());
      for (const auto& group_field : group_data) {
        if (group_field.number == 4) {
          changed = true;
          specifics_changed = true;
          continue;
        }
        kept.push_back(group_field);
      }
      specifics_field.payload = Repack(kept);
      specifics_field.raw = PackField(specifics_field.number,
                                      specifics_field.wire,
                                      specifics_field.payload);
    }

    if (specifics_changed) {
      outer_field.payload = Repack(specifics);
      outer_field.raw =
          PackField(outer_field.number, outer_field.wire, outer_field.payload);
    }
  }

  if (changed) value = Repack(outer);
  return true;
}

bool UpdateTab(std::string& value, const TabTarget& target,
               uint64_t update_time) {
  std::vector<Field> outer;
  if (!ParseFields(value, outer)) return false;

  bool changed = false;
  for (auto& outer_field : outer) {
    if (!(outer_field.number == 2 && outer_field.wire == 2)) continue;
    std::vector<Field> specifics;
    if (!ParseFields(outer_field.payload, specifics)) return false;
    bool specifics_changed = false;

    for (auto& specifics_field : specifics) {
      if (specifics_field.number == 3 && specifics_field.wire == 0) {
        specifics_field.payload = Varint(update_time);
        specifics_field.raw = PackField(specifics_field.number,
                                        specifics_field.wire,
                                        specifics_field.payload);
        specifics_changed = true;
      }
      if (!(specifics_field.number == 5 && specifics_field.wire == 2)) continue;

      std::vector<Field> tab_data;
      if (!ParseFields(specifics_field.payload, tab_data)) return false;
      bool has_group = false;
      bool has_position = false;

      for (auto& f : tab_data) {
        if (f.number == 1 && f.wire == 2) {
          has_group = true;
          if (f.payload != target.group_guid) {
            f.payload = target.group_guid;
            f.raw = PackField(f.number, f.wire, f.payload);
            changed = true;
          }
        } else if (f.number == 2 && f.wire == 0) {
          has_position = true;
          const std::string position = Varint(target.position);
          if (f.payload != position) {
            f.payload = position;
            f.raw = PackField(f.number, f.wire, f.payload);
            changed = true;
          }
        }
      }

      if (!has_group) {
        Field f;
        f.number = 1;
        f.wire = 2;
        f.payload = target.group_guid;
        f.raw = PackField(f.number, f.wire, f.payload);
        tab_data.insert(tab_data.begin(), std::move(f));
        changed = true;
      }
      if (!has_position) {
        Field f;
        f.number = 2;
        f.wire = 0;
        f.payload = Varint(target.position);
        f.raw = PackField(f.number, f.wire, f.payload);
        tab_data.push_back(std::move(f));
        changed = true;
      }

      specifics_field.payload = Repack(tab_data);
      specifics_field.raw = PackField(specifics_field.number,
                                      specifics_field.wire,
                                      specifics_field.payload);
      specifics_changed = true;
    }

    if (specifics_changed) {
      outer_field.payload = Repack(specifics);
      outer_field.raw =
          PackField(outer_field.number, outer_field.wire, outer_field.payload);
    }
  }

  if (changed) value = Repack(outer);
  return true;
}

int Dump(const std::string& db_path) {
  auto db = OpenDb(db_path);
  if (!db) return 1;
  std::unique_ptr<leveldb::Iterator> it(
      db->NewIterator(leveldb::ReadOptions()));
  for (it->SeekToFirst(); it->Valid(); it->Next()) {
    const auto key = it->key();
    if (!key.starts_with(kPrefix)) continue;
    std::cout << key.size() << '\t';
    PrintHex(key);
    std::cout << '\t' << it->value().size() << '\t';
    PrintHex(it->value());
    std::cout << '\n';
  }
  if (!it->status().ok()) {
    std::cerr << it->status().ToString() << "\n";
    return 1;
  }
  return 0;
}

int UnpinAll(const std::string& db_path) {
  auto db = OpenDb(db_path);
  if (!db) return 1;

  leveldb::WriteBatch batch;
  int groups = 0;
  int changed = 0;
  int unchanged = 0;
  int parse_failed = 0;

  std::unique_ptr<leveldb::Iterator> it(
      db->NewIterator(leveldb::ReadOptions()));
  for (it->Seek(kDataPrefix); it->Valid(); it->Next()) {
    const std::string key = it->key().ToString();
    if (!StartsWith(key, kDataPrefix)) break;
    std::string value = it->value().ToString();
    std::string updated = value;
    ++groups;
    if (!RemovePinnedPosition(updated)) {
      ++parse_failed;
      continue;
    }
    if (updated == value) {
      ++unchanged;
      continue;
    }
    batch.Put(key, updated);
    ++changed;
  }

  if (parse_failed) {
    std::cerr << "parse_failed=" << parse_failed << "; no writes committed\n";
    return 1;
  }
  leveldb::WriteOptions wo;
  wo.sync = true;
  const auto write = db->Write(wo, &batch);
  if (!write.ok()) {
    std::cerr << write.ToString() << "\n";
    return 1;
  }
  std::cout << "groups=" << groups << " changed=" << changed
            << " unchanged=" << unchanged << " parse_failed=" << parse_failed
            << "\n";
  return 0;
}

int DeleteEntities(const std::string& db_path, const std::string& guid_file) {
  const auto guids = ReadGuidSet(guid_file);
  if (guids.empty()) {
    std::cerr << "no guids loaded\n";
    return 2;
  }
  auto db = OpenDb(db_path);
  if (!db) return 1;

  leveldb::WriteBatch batch;
  int dt_found = 0;
  int md_found = 0;
  int dt_missing = 0;
  int md_missing = 0;
  for (const auto& guid : guids) {
    const std::string dt_key = std::string(kDataPrefix) + guid;
    const std::string md_key = std::string(kMetaPrefix) + guid;
    std::string value;
    auto st = db->Get(leveldb::ReadOptions(), dt_key, &value);
    if (st.ok()) {
      ++dt_found;
      batch.Delete(dt_key);
    } else if (st.IsNotFound()) {
      ++dt_missing;
    } else {
      std::cerr << "get failed for " << dt_key << ": " << st.ToString()
                << "\n";
      return 1;
    }
    st = db->Get(leveldb::ReadOptions(), md_key, &value);
    if (st.ok()) {
      ++md_found;
      batch.Delete(md_key);
    } else if (st.IsNotFound()) {
      ++md_missing;
    } else {
      std::cerr << "get failed for " << md_key << ": " << st.ToString()
                << "\n";
      return 1;
    }
  }

  leveldb::WriteOptions wo;
  wo.sync = true;
  const auto write = db->Write(wo, &batch);
  if (!write.ok()) {
    std::cerr << write.ToString() << "\n";
    return 1;
  }
  std::cout << "entity_guids=" << guids.size() << " dt_found=" << dt_found
            << " md_found=" << md_found << " dt_missing=" << dt_missing
            << " md_missing=" << md_missing << "\n";
  return 0;
}

int MergeTabs(const std::string& db_path, const std::string& targets_file,
              const std::string& delete_groups_file) {
  const auto targets = ReadTargets(targets_file);
  const auto delete_groups = ReadGuidSet(delete_groups_file);
  if (targets.empty() || delete_groups.empty()) {
    std::cerr << "empty targets or delete set\n";
    return 2;
  }
  auto db = OpenDb(db_path);
  if (!db) return 1;

  leveldb::WriteBatch batch;
  const uint64_t update_time = NowWindowsEpochMicros();
  int tabs_found = 0;
  int tabs_changed = 0;
  int tabs_missing = 0;
  int parse_failed = 0;
  for (const auto& [tab_guid, target] : targets) {
    const std::string key = std::string(kDataPrefix) + tab_guid;
    std::string value;
    const auto get = db->Get(leveldb::ReadOptions(), key, &value);
    if (get.IsNotFound()) {
      ++tabs_missing;
      continue;
    }
    if (!get.ok()) {
      std::cerr << "get failed for " << key << ": " << get.ToString() << "\n";
      return 1;
    }
    ++tabs_found;
    std::string updated = value;
    if (!UpdateTab(updated, target, update_time)) {
      ++parse_failed;
      continue;
    }
    if (updated != value) {
      batch.Put(key, updated);
      ++tabs_changed;
    }
  }
  if (parse_failed) {
    std::cerr << "parse_failed=" << parse_failed << "; no writes committed\n";
    return 1;
  }

  int dt_deleted = 0;
  int md_deleted = 0;
  int delete_missing = 0;
  for (const auto& group_guid : delete_groups) {
    const std::string dt_key = std::string(kDataPrefix) + group_guid;
    const std::string md_key = std::string(kMetaPrefix) + group_guid;
    std::string value;
    auto st = db->Get(leveldb::ReadOptions(), dt_key, &value);
    if (st.ok()) {
      batch.Delete(dt_key);
      ++dt_deleted;
    } else if (st.IsNotFound()) {
      ++delete_missing;
    } else {
      std::cerr << "get failed for " << dt_key << ": " << st.ToString()
                << "\n";
      return 1;
    }
    st = db->Get(leveldb::ReadOptions(), md_key, &value);
    if (st.ok()) {
      batch.Delete(md_key);
      ++md_deleted;
    } else if (!st.IsNotFound()) {
      std::cerr << "get failed for " << md_key << ": " << st.ToString()
                << "\n";
      return 1;
    }
  }

  leveldb::WriteOptions wo;
  wo.sync = true;
  const auto write = db->Write(wo, &batch);
  if (!write.ok()) {
    std::cerr << write.ToString() << "\n";
    return 1;
  }

  std::cout << "tab_targets=" << targets.size() << " tabs_found=" << tabs_found
            << " tabs_changed=" << tabs_changed
            << " tabs_missing=" << tabs_missing
            << " groups_to_delete=" << delete_groups.size()
            << " dt_deleted=" << dt_deleted << " md_deleted=" << md_deleted
            << " delete_missing=" << delete_missing
            << " parse_failed=" << parse_failed << "\n";
  return 0;
}

int CleanOrphans(const std::string& db_path, const std::string& guid_file) {
  const auto guids = ReadGuidSet(guid_file);
  if (guids.empty()) {
    std::cerr << "no guids loaded\n";
    return 2;
  }
  auto db = OpenDb(db_path);
  if (!db) return 1;

  leveldb::WriteBatch batch;
  int found = 0;
  int missing = 0;
  for (const auto& guid : guids) {
    const std::string dt_key = std::string(kDataPrefix) + guid;
    const std::string md_key = std::string(kMetaPrefix) + guid;
    std::string value;
    auto st = db->Get(leveldb::ReadOptions(), dt_key, &value);
    if (st.ok()) {
      ++found;
      batch.Delete(dt_key);
    } else if (st.IsNotFound()) {
      ++missing;
    } else {
      std::cerr << "get failed for " << dt_key << ": " << st.ToString()
                << "\n";
      return 1;
    }
    st = db->Get(leveldb::ReadOptions(), md_key, &value);
    if (st.ok()) batch.Delete(md_key);
  }

  leveldb::WriteOptions wo;
  wo.sync = true;
  const auto write = db->Write(wo, &batch);
  if (!write.ok()) {
    std::cerr << write.ToString() << "\n";
    return 1;
  }
  std::cout << "orphan_tab_guids=" << guids.size() << " found=" << found
            << " missing=" << missing << "\n";
  return 0;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 3) {
    std::cerr << "usage: leveldb_saved_tab_groups <command> <leveldb-dir> [files...]\n"
              << "commands: dump, unpin-all, delete-entities, merge-tabs, clean-orphans\n";
    return 2;
  }

  const std::string command = argv[1];
  const std::string db_path = argv[2];
  if (command == "dump" && argc == 3) return Dump(db_path);
  if (command == "unpin-all" && argc == 3) return UnpinAll(db_path);
  if (command == "delete-entities" && argc == 4) {
    return DeleteEntities(db_path, argv[3]);
  }
  if (command == "merge-tabs" && argc == 5) {
    return MergeTabs(db_path, argv[3], argv[4]);
  }
  if (command == "clean-orphans" && argc == 4) {
    return CleanOrphans(db_path, argv[3]);
  }

  std::cerr << "invalid arguments for command: " << command << "\n";
  return 2;
}
