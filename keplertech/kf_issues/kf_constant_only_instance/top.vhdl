-- A child entity whose outputs are constants (like Microwatt's nonrandom.vhdl
-- `random`), XORed with an input in the parent.
library ieee;
use ieee.std_logic_1164.all;

entity const_src is
    port(clk : in std_ulogic; data : out std_ulogic_vector(3 downto 0));
end const_src;

architecture rtl of const_src is
begin
    data <= (others => '1');
end rtl;

library ieee;
use ieee.std_logic_1164.all;

entity top is
    port(clk : in std_ulogic; a : in std_ulogic_vector(3 downto 0);
         q : out std_ulogic_vector(3 downto 0); r : out std_ulogic_vector(3 downto 0));
end top;

architecture rtl of top is
    signal c : std_ulogic_vector(3 downto 0);
begin
    src : entity work.const_src port map(clk => clk, data => c);
    q <= a xor c;
    r <= a;
end rtl;
