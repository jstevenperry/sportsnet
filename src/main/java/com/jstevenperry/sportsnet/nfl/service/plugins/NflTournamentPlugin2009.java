/*
 * Copyright © 2021 J. Steven Perry
 * All rights reserved.
 */

package com.jstevenperry.sportsnet.nfl.service.plugins;

import com.jstevenperry.sportsnet.framework.model.NetworkRunnerPluginOutputType;
import com.jstevenperry.sportsnet.framework.persistence.SeasonDataDao;
import com.jstevenperry.sportsnet.nfl.model.NflSeasonData;

public class NflTournamentPlugin2009 extends AbstractNflTournamentRunnerPlugin {
    public NflTournamentPlugin2009(final SeasonDataDao<NflSeasonData> seasonDataDao) {
        super(seasonDataDao);
    }

    @Override
    public Integer getTournamentYear() {
        return 2009;
    }

    @Override
    public String getTournamentYearForDisplay() {
        return String.format("%s (%s)", "2009-10", getOutputType());
    }

    @Override
    public NetworkRunnerPluginOutputType getOutputType() {
        return NetworkRunnerPluginOutputType.TEAM_RANKING;
    }
}
