/**
 * Structured Event Log & JSON Match Exporter
 */

export class EventLog {
  constructor() {
    this.entries = [];
  }

  clear() {
    this.entries = [];
  }

  add(round, phase, type, message, data = null) {
    const entry = {
      id: this.entries.length + 1,
      timestamp: new Date().toISOString(),
      round,
      phase,
      type,
      message,
      data
    };
    this.entries.push(entry);
    return entry;
  }

  getAll() {
    return [...this.entries];
  }
}
