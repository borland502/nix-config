{lib}: let
  c = import ./colors.nix;
  rgb = hex: let
    channel = i: lib.trivial.fromHexString (builtins.substring i 2 hex);
  in {
    r = channel 1;
    g = channel 3;
    b = channel 5;
  };
  fg = color: {inherit color;};
  active = {
    color = c.base10;
    background-color = c.base0C;
  };
  # Git's delta parser requires quotes around hexadecimal colors.
  colorPair = fgColor: bgColor: ''"${fgColor}" "${bgColor}"'';
in {
  delta = {
    file-style = ''bold "${c.base0C}"'';
    file-decoration-style = ''"${c.base0D}" ul'';
    hunk-header-style = ''file line-number syntax "${c.base01}"'';
    hunk-header-decoration-style = ''"${c.base0D}" box'';
    line-numbers-left-style = ''"${c.base04}"'';
    line-numbers-right-style = ''"${c.base04}"'';
    line-numbers-minus-style = ''"${c.base08}"'';
    line-numbers-plus-style = ''"${c.base0B}"'';
    minus-style = colorPair c.base08 c.base10;
    plus-style = colorPair c.base0B c.base10;
    minus-emph-style = colorPair c.base10 c.base08;
    plus-emph-style = colorPair c.base10 c.base0B;
  };

  # Both Glow and Gum read Glamour styles. Keep structural Markdown markers
  # so lists, code, and headings remain legible without color.
  glamour = {
    document = {
      color = c.base05;
      margin = 2;
      block_prefix = "\n";
      block_suffix = "\n";
    };
    heading = {
      color = c.base0C;
      bold = true;
      block_suffix = "\n";
    };
    h1 = {
      color = c.base10;
      background_color = c.base0C;
      prefix = " # ";
      suffix = " ";
    };
    h2 = {
      prefix = "## ";
      color = c.extras.lavender;
    };
    h3 = {
      prefix = "### ";
      color = c.base0B;
    };
    h4.prefix = "#### ";
    h5.prefix = "##### ";
    h6.prefix = "###### ";
    block_quote = {
      indent = 1;
      indent_token = "│ ";
      color = c.base04;
    };
    list.level_indent = 2;
    item.block_prefix = "• ";
    enumeration.block_prefix = ". ";
    task = {
      ticked = "☑ ";
      unticked = "☐ ";
    };
    horizontal_rule.format = "\n────────\n";
    strong = {
      bold = true;
      color = c.base06;
    };
    emph.italic = true;
    strikethrough.crossed_out = true;
    link = {
      color = c.base0C;
      underline = true;
    };
    link_text = fg c.base08;
    code = {
      color = c.base0B;
      background_color = c.base01;
      prefix = " ";
      suffix = " ";
    };
    code_block = {
      color = c.base06;
      margin = 2;
    };
    table = {
      center_separator = "┼";
      column_separator = "│";
      row_separator = "─";
    };
  };

  gum = {
    GUM_CHOOSE_CURSOR_FOREGROUND = c.base0B;
    GUM_CHOOSE_HEADER_FOREGROUND = c.extras.lavender;
    GUM_CHOOSE_ITEM_FOREGROUND = c.base0C;
    GUM_CHOOSE_SELECTED_FOREGROUND = c.extras.lavender;
    GUM_CONFIRM_PROMPT_FOREGROUND = c.base06;
    GUM_CONFIRM_SELECTED_BACKGROUND = c.base0B;
    GUM_CONFIRM_SELECTED_FOREGROUND = c.base10;
    GUM_CONFIRM_UNSELECTED_BACKGROUND = c.base01;
    GUM_CONFIRM_UNSELECTED_FOREGROUND = c.base05;
    GUM_INPUT_CURSOR_FOREGROUND = c.base0B;
    GUM_INPUT_HEADER_FOREGROUND = c.extras.lavender;
    GUM_INPUT_PLACEHOLDER_FOREGROUND = c.base04;
    GUM_INPUT_PROMPT_FOREGROUND = c.base0C;
    GUM_FILTER_INDICATOR_FOREGROUND = c.base0B;
    GUM_FILTER_MATCH_FOREGROUND = c.base0A;
    GUM_FILTER_PROMPT_FOREGROUND = c.base0C;
    GUM_FILTER_HEADER_FOREGROUND = c.extras.lavender;
    GUM_FILTER_SELECTED_PREFIX_FOREGROUND = c.base0B;
    GUM_FILTER_PLACEHOLDER_FOREGROUND = c.base04;
    GUM_FILE_CURSOR_FOREGROUND = c.base0B;
    GUM_FILE_SYMLINK_FOREGROUND = c.base0C;
    GUM_FILE_DIRECTORY_FOREGROUND = c.extras.lavender;
    GUM_FILE_FILE_FOREGROUND = c.base05;
    GUM_FILE_SELECTED_FOREGROUND = c.base0A;
    GUM_FILE_PERMISSIONS_FOREGROUND = c.base04;
    GUM_LOG_KEY_FOREGROUND = c.base0C;
    GUM_LOG_VALUE_FOREGROUND = c.base0B;
    GUM_LOG_TIME_FOREGROUND = c.base04;
    GUM_LOG_PREFIX_FOREGROUND = c.extras.lavender;
    GUM_SPIN_SPINNER_FOREGROUND = c.base0B;
    GUM_SPIN_TITLE_FOREGROUND = c.base0C;
    GUM_TABLE_BORDER_FOREGROUND = c.base02;
    GUM_TABLE_HEADER_FOREGROUND = c.base0C;
    GUM_TABLE_CELL_FOREGROUND = c.base05;
    GUM_TABLE_SELECTED_BACKGROUND = c.base0C;
    GUM_TABLE_SELECTED_FOREGROUND = c.base10;
    GUM_WRITE_CURSOR_FOREGROUND = c.base0B;
    GUM_WRITE_HEADER_FOREGROUND = c.extras.lavender;
    GUM_WRITE_PROMPT_FOREGROUND = c.base0C;
    GUM_WRITE_PLACEHOLDER_FOREGROUND = c.base04;
    GUM_WRITE_LINE_NUMBER_FOREGROUND = c.base04;
    GUM_PAGER_LINE_NUMBER_FOREGROUND = c.base04;
    GUM_PAGER_MATCH_BACKGROUND = c.base0A;
    GUM_PAGER_MATCH_FOREGROUND = c.base10;
    GUM_PAGER_MATCH_HIGH_BACKGROUND = c.base08;
    GUM_PAGER_MATCH_HIGH_FOREGROUND = c.base10;
  };

  lnav = {
    "$schema" = "https://lnav.org/schemas/config-v1.schema.json";
    ui = {
      theme = "monokai-spectrumish";
      theme-defs.monokai-spectrumish = {
        styles = {
          text = {
            color = c.base05;
            background-color = c.base00;
          };
          selected-text = active;
          error = fg c.base08;
          warning = fg c.base0A;
          ok = fg c.base0B;
          info = fg c.base0C;
          hyperlink = fg c.extras.lavender;
        };
        log-level-styles = {
          warning = fg c.base0A;
          error = fg c.base08;
          critical = fg c.base09;
          fatal = {
            color = c.base10;
            background-color = c.base08;
            bold = true;
          };
        };
      };
    };
  };

  tealdeer.style = {
    description.foreground.rgb = rgb c.base05;
    command_name = {
      foreground.rgb = rgb c.extras.lavender;
      bold = true;
    };
    example_text.foreground.rgb = rgb c.base0B;
    example_code.foreground.rgb = rgb c.base0C;
    example_variable = {
      foreground.rgb = rgb c.base0A;
      underline = true;
    };
  };

  # Reusable opt-in diagram fragment. Shared diagrams keep their own defaults.
  d2 = ''
    vars: {
      d2-config: {
        theme-id: 200
        theme-overrides: {
          N1: "${c.base06}"
          N2: "${c.base05}"
          N3: "${c.base04}"
          N4: "${c.base02}"
          N5: "${c.base01}"
          N6: "${c.extras.darkMidtone}"
          N7: "${c.base00}"
          B1: "${c.base0C}"
          B2: "${c.extras.lavender}"
          B3: "${c.base0D}"
          B4: "${c.base01}"
          B5: "${c.base10}"
          B6: "${c.base00}"
        }
      }
    }
  '';
}
