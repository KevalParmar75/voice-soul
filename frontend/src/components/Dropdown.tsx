"use client";

import { useState, type ReactNode } from "react";
import { Selector } from "@astryxdesign/core/Selector";
import { AudioLines } from "lucide-react";

type Choice = {
  value: string;
  label: string;
  description?: string;
  icon?: ReactNode;
};

type Props = {
  label: string;
  options: Choice[];
  value?: string;
  defaultValue?: string;
  name?: string;
  placeholder?: string;
  isDisabled?: boolean;
  isLabelHidden?: boolean;
  onChange?: (value: string) => void;
};

export function Dropdown({
  label,
  options,
  value,
  defaultValue,
  name,
  placeholder,
  isDisabled,
  isLabelHidden,
  onChange,
}: Props) {
  const [local, setLocal] = useState(defaultValue ?? options[0]?.value);
  const searchable = options.length >= 8;
  return (
    <div className="svw-dropdown">
      <Selector
        label={label}
        isLabelHidden={isLabelHidden}
        controlClassName="svw-dropdown-control"
        width="100%"
        placement="below"
        presentation="adaptive"
        htmlName={name}
        value={value ?? local}
        placeholder={placeholder}
        isDisabled={isDisabled || !options.length}
        options={options}
        hasSearch={searchable}
        searchPlaceholder={
          label.startsWith("Voice")
            ? "Search voices or languages"
            : "Search options"
        }
        onChange={(next) => {
          if (value === undefined) setLocal(next);
          onChange?.(next);
        }}
      />
    </div>
  );
}

export function voiceChoice(value: string, language: string): Choice {
  const [name, , style] = value.split("_");
  const styles: Record<string, string> = {
    customer: "Customer support",
    conversation: "Conversational",
    conversational: "Conversational",
    devotional: "Devotional",
    companion: "Companion",
    narration: "Narration",
  };
  return {
    value,
    label: language + " · " + name[0].toUpperCase() + name.slice(1),
    description: styles[style] || style,
    icon: <AudioLines size={17} aria-hidden />,
  };
}
