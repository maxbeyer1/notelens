import { Command } from "@tauri-apps/plugin-shell";

export interface BackendState {
  isStarting: boolean;
  isRunning: boolean;
  lastError: Error | null;
}

export class BackendService {
  private static instance: BackendService;
  private state: BackendState = {
    isStarting: false,
    isRunning: false,
    lastError: null,
  };
  private stateListeners = new Set<(state: BackendState) => void>();

  private constructor() {}

  public static getInstance(): BackendService {
    if (!BackendService.instance) {
      BackendService.instance = new BackendService();
    }
    return BackendService.instance;
  }

  public async startBackend(): Promise<void> {
    if (this.state.isStarting || this.state.isRunning) {
      return;
    }

    this.setState({ isStarting: true, lastError: null });

    try {
      console.log("Starting NoteLens backend sidecar...");

      const command = Command.sidecar("binaries/notelens-backend");
      const output = await command.spawn();

      console.log("Backend output:", output);

      console.log("Backend sidecar started successfully");
      this.setState({
        isStarting: false,
        isRunning: true,
        lastError: null,
      });
    } catch (error) {
      console.error("Failed to start backend sidecar:", error);
      this.setState({
        isStarting: false,
        isRunning: false,
        lastError: error as Error,
      });
      throw error;
    }
  }

  public getState(): BackendState {
    return { ...this.state };
  }

  public onStateChange(listener: (state: BackendState) => void): () => void {
    this.stateListeners.add(listener);

    // Return cleanup function
    return () => {
      this.stateListeners.delete(listener);
    };
  }

  private setState(newState: Partial<BackendState>): void {
    this.state = { ...this.state, ...newState };

    // Notify listeners
    this.stateListeners.forEach((listener) => {
      try {
        listener(this.state);
      } catch (error) {
        console.error("Error in backend state listener:", error);
      }
    });
  }
}

export const backendService = BackendService.getInstance();
