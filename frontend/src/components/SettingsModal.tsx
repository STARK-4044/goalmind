import { useEffect, useState } from "react";
import { Button, ButtonGroup, Description, Input, Label, Modal, Switch, TextField } from "@heroui/react";
import type { Settings, SkillLevel } from "../lib/types";

interface Props {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  settings: Settings;
  onSave: (s: Settings) => void;
}

const LEVELS: SkillLevel[] = ["beginner", "intermediate", "advanced"];

export function SettingsModal({ isOpen, onOpenChange, settings, onSave }: Props) {
  const [draft, setDraft] = useState(settings);
  useEffect(() => {
    if (isOpen) setDraft(settings);
  }, [isOpen, settings]);

  const set = <K extends keyof Settings>(k: K, v: Settings[K]) => setDraft((d) => ({ ...d, [k]: v }));

  return (
    <Modal>
      <Modal.Backdrop isOpen={isOpen} onOpenChange={onOpenChange}>
        <Modal.Container size="md">
          <Modal.Dialog>
            <Modal.CloseTrigger />
            <Modal.Header>
              <Modal.Heading>Settings</Modal.Heading>
            </Modal.Header>
            <Modal.Body className="flex flex-col gap-5">
              <div className="flex items-start justify-between gap-4">
                <div className="flex flex-col gap-0.5">
                  <span className="text-sm font-medium">Demo mode</span>
                  <span className="text-xs text-muted">Use built-in sample replies instead of the GoalMind server.</span>
                </div>
                <Switch aria-label="Demo mode" isSelected={draft.demoMode} onChange={(v) => set("demoMode", v)}>
                  <Switch.Control>
                    <Switch.Thumb />
                  </Switch.Control>
                </Switch>
              </div>

              <TextField value={draft.serverUrl} onChange={(v) => set("serverUrl", v)} isDisabled={draft.demoMode}>
                <Label>Server URL</Label>
                <Input placeholder="Leave empty to use the dev proxy" />
                <Description>Leave empty in development: requests go through Vite to 127.0.0.1:8000.</Description>
              </TextField>

              <TextField type="password" value={draft.apiKey} onChange={(v) => set("apiKey", v)} isDisabled={draft.demoMode}>
                <Label>API key</Label>
                <Input placeholder="GOALMIND_API_KEY value" autoComplete="off" />
                <Description>Sent as the X-API-Key header. Stored only in this browser.</Description>
              </TextField>

              <div className="flex flex-col gap-2">
                <Label>Your skill level</Label>
                <ButtonGroup size="sm" variant="tertiary" className="self-start">
                  {LEVELS.map((l) => (
                    <Button
                      key={l}
                      className="capitalize"
                      variant={draft.skillLevel === l ? "primary" : "tertiary"}
                      onPress={() => set("skillLevel", l)}
                      aria-pressed={draft.skillLevel === l}
                    >
                      {l}
                    </Button>
                  ))}
                </ButtonGroup>
              </div>
            </Modal.Body>
            <Modal.Footer>
              <Button variant="secondary" slot="close">
                Cancel
              </Button>
              <Button
                variant="primary"
                onPress={() => {
                  onSave(draft);
                  onOpenChange(false);
                }}
              >
                Save
              </Button>
            </Modal.Footer>
          </Modal.Dialog>
        </Modal.Container>
      </Modal.Backdrop>
    </Modal>
  );
}
