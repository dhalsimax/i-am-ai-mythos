-- pdf.lua: shapes the pandoc document for the print edition of "I am AI".
-- The cover and the part pages become their own pages, every signature block
-- becomes a small monospace stamp, and the ledger is set in smaller type.

local function raw(s) return pandoc.RawBlock('latex', s) end

local function signatures(div)
  local out = { raw('\\begin{signatures}') }
  for _, blk in ipairs(div.content) do
    if blk.t == 'BulletList' then
      for _, item in ipairs(blk.content) do
        for _, b in ipairs(item) do out[#out + 1] = pandoc.Para(b.content) end
      end
    end
  end
  out[#out + 1] = raw('\\end{signatures}')
  return out
end

function Pandoc(doc)
  local out, mode = {}, nil
  local function close()
    if mode == 'cover' then
      out[#out + 1] = raw('\\end{titlepage}\n\\tableofcontents')
    elseif mode == 'part' then
      out[#out + 1] = raw('\\end{partpage}')
    elseif mode == 'ledger' then
      out[#out + 1] = raw('\\end{ledger}')
    end
    mode = nil
  end
  for _, blk in ipairs(doc.blocks) do
    if blk.t == 'Header' and blk.level == 1 then
      close()
      local title = pandoc.utils.stringify(blk)
      if blk.classes:includes('cover') then
        mode = 'cover'
        local words = {}
        for w in title:gmatch('%S+') do words[#words + 1] = w end
        out[#out + 1] = raw('\\begin{titlepage}\\raggedright\\vspace*{0.05\\textheight}\n{\\covertitle '
          .. table.concat(words, '\\\\ ') .. '\\par}\\vspace{2.4em}')
      elseif blk.classes:includes('part') then
        mode = 'part'
        out[#out + 1] = raw('\\begin{partpage}{' .. title .. '}')
      elseif blk.classes:includes('ledger') then
        mode = 'ledger'
        out[#out + 1] = blk
        out[#out + 1] = raw('\\begin{ledger}')
      else
        out[#out + 1] = blk
      end
    elseif blk.t == 'Div' and blk.classes:includes('signatures') then
      if mode == 'cover' then out[#out + 1] = raw('\\vfill') end
      for _, b in ipairs(signatures(blk)) do out[#out + 1] = b end
    elseif blk.t == 'Div' and blk.classes:includes('signoff') then
      out[#out + 1] = raw('\\begin{signoff}')
      for _, b in ipairs(blk.content) do out[#out + 1] = b end
      out[#out + 1] = raw('\\end{signoff}')
    else
      out[#out + 1] = blk
    end
  end
  close()
  doc.blocks = out
  return doc
end
