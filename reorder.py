import re

def reorder():
    with open("frontend/src/components/Sidebar.jsx", "r") as f:
        content = f.read()

    # Find the start of the <aside> block
    aside_start = content.find('<aside className="w-72 min-w-[288px] bg-surface-1 border-r border-border overflow-y-auto hidden md:flex flex-col z-0">')
    
    # We will just replace the entire content between aside_start and the end of the file.
    # To do this safely, we will extract the chunks.
    upload_start = content.find('{/* Upload */}', aside_start)
    files_start = content.find('{/* Files */}', upload_start)
    collections_start = content.find('{/* Collections */}', files_start)
    history_start = content.find('{/* Chat History */}', collections_start)
    aside_end = content.find('</aside>', history_start)
    
    upload_block = content[upload_start:files_start]
    files_block = content[files_start:collections_start]
    collections_block = content[collections_start:history_start]
    history_block = content[history_start:aside_end]
    
    # Let's rebuild the history block to extract the New Chat button
    new_chat_button = """
      {/* Primary Action */}
      <div className="p-4 border-b border-border">
        <button
          onClick={() => setActiveSessionId(null)}
          className="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-accent hover:bg-accent-light text-white font-medium rounded-lg shadow-sm shadow-accent/20 transition-all cursor-pointer"
        >
          <Plus size={16} /> New Chat
        </button>
      </div>
"""
    
    # Remove the old New Chat button from history block
    history_block = re.sub(r'<button\s+onClick=\{\(\) => setActiveSessionId\(null\)\}\s+className="w-full flex items-center gap-2 mb-3 px-3 py-1.5 rounded-lg border border-border hover:border-border-hover text-xs text-txt-3 hover:text-txt transition cursor-pointer"\s*>\s*<Plus size=\{12\} /> New Chat\s*</button>', '', history_block, flags=re.DOTALL)
    
    # Change history block title
    history_block = history_block.replace('History', 'Recent Chats').replace("<ChevronDown size={12} /> : <ChevronRight size={12} />}", "<ChevronDown size={12} /> : <ChevronRight size={12} />}\n          <MessageSquare size={12} />")
    
    # Build Knowledge Base section
    knowledge_base = f"""
      {{/* Knowledge Base */}}
      <section className="border-t border-border bg-surface-2/30 mt-auto">
        <button onClick={{() => toggleSection('docs')}}
          className="flex items-center justify-between p-4 text-[0.75rem] font-semibold text-txt-2 uppercase tracking-wider w-full cursor-pointer hover:text-txt transition"
        >
          <div className="flex items-center gap-2">
            <Database size={{14}} />
            Knowledge Base
          </div>
          {{expandedSections.docs ? <ChevronDown size={{14}} /> : <ChevronRight size={{14}} />}}
        </button>

        <AnimatePresence>
          {{expandedSections.docs && (
            <motion.div initial={{{{ opacity: 0, height: 0 }}}} animate={{{{ opacity: 1, height: 'auto' }}}} exit={{{{ opacity: 0, height: 0 }}}}>
              {upload_block.replace('{/* Upload */}', '')}
              {files_block.replace('{/* Files */}', '')}
            </motion.div>
          )}}
        </AnimatePresence>
      </section>
"""

    new_aside = content[:aside_start + len('<aside className="w-72 min-w-[288px] bg-surface-1 border-r border-border overflow-y-auto hidden md:flex flex-col z-0">')] + new_chat_button + "\n" + history_block + "\n" + knowledge_base + "\n    </aside>\n  )\n}\n"
    
    with open("frontend/src/components/Sidebar.jsx", "w") as f:
        f.write(new_aside)

if __name__ == "__main__":
    reorder()
